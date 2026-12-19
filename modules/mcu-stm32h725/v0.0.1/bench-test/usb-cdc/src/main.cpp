// USB CDC bring-up test for the STM32H72x.
//
// Proves the one-cable path the mcu-stm32h725 module relies on: flash over the ROM
// bootloader's USB DFU, reset into the application, and get a USB serial port back on the
// same connector (PA11/PA12, USB full speed). The application can also send the chip back
// into the ROM DFU bootloader on a host request, so a firmware update needs no BOOT0 button.
//
// The firmware does not wait for a host, and it sends nothing the host did not ask for. A
// headless node must run with nothing on the other end of the cable. And on a freshly
// enumerated port the Linux tty echoes received bytes until the terminal program switches
// it to raw mode, so anything sent unasked can come straight back as input.

#include <Arduino.h>

namespace {

constexpr uint32_t heartbeatPeriodMilliseconds = 500;
constexpr size_t lineBufferLength = 80;

// AN2606 Rev 71, section 62 (STM32H72xxx/73xxx): the ROM bootloader starts at 0x1FF09800,
// and its version byte is at 0x1FF1E7FE (0x92 = V9.2, 0x93 = V9.3).
constexpr uint32_t systemBootloaderAddress = 0x1FF09800UL;
constexpr uint32_t bootloaderIdAddress = 0x1FF1E7FEUL;

// The request to enter the bootloader is kept in an RTC backup register. The backup domain
// keeps it through a system reset, and a power cycle clears it (the Nucleo has no VBAT
// battery), so a lost request can never trap the chip in the bootloader.
constexpr uint32_t bootloaderRequestValue = 0xB007D1F0UL;

// The Arduino convention for "reboot into the bootloader": the host opens the port at
// 1200 baud and closes it again. It arrives as USB control requests (SET_LINE_CODING and
// SET_CONTROL_LINE_STATE), so no data byte can trigger it by accident.
constexpr uint32_t bootloaderTouchBaud = 1200;

char lineBuffer[lineBufferLength];
size_t lineLength = 0;
uint32_t lastHeartbeatMilliseconds = 0;
// The core supply this board uses: LDO on the Nucleo-H723ZG. The mcu-stm32h725 module
// needs PWR_DIRECT_SMPS_SUPPLY instead.
constexpr uint32_t requestedSupplyConfig = PWR_LDO_SUPPLY;

// PWR_CR3's supply bits can be written once per power-on; later writes are ignored. Two
// writers can get there before SystemClock_Config: ROM bootloader V9.2 (AN2606 Table 144),
// and the startup code's ExitRun0Mode, which writes the supply first thing after every
// reset when the variant defines a USE_PWR_* macro. The Nucleo-H723ZG variant defines
// USE_PWR_LDO_SUPPLY, so on this board the value below is always after ExitRun0Mode's write
// and cannot show what the ROM did. These record the value SystemClock_Config found and
// whether the requested setting reads back.
uint32_t powerControl3BeforeSupplyConfig = 0;
HAL_StatusTypeDef supplyConfigStatus = HAL_OK;
bool supplyConfigApplied = false;

volatile uint32_t &bootloaderRequestRegister() {
  return RTC->BKP7R;
}

// Bench diagnostics, kept in backup registers so they survive resets and bootloader visits
// (until a power cycle): how often the application started, and how often it jumped to the
// ROM bootloader on a request.
volatile uint32_t &applicationStartCount() {
  return RTC->BKP6R;
}

volatile uint32_t &bootloaderJumpCount() {
  return RTC->BKP5R;
}

// RCC_RSR at the latest application start (its reset-cause flags), cleared after reading,
// so each value covers only what happened since the application's previous start.
volatile uint32_t &resetCauseAtLatestStart() {
  return RTC->BKP4R;
}

// DBP takes effect after a delay, so a write straight after setting it can be lost; the
// HAL's RTC clock setup waits for it the same way.
void enableBackupRegisterWrites() {
  SET_BIT(RCC->APB4ENR, RCC_APB4ENR_RTCAPBEN);
  (void)READ_BIT(RCC->APB4ENR, RCC_APB4ENR_RTCAPBEN);  // Clock enable takes effect first.
  SET_BIT(PWR->CR1, PWR_CR1_DBP);
  while (READ_BIT(PWR->CR1, PWR_CR1_DBP) == 0U) {
  }
}

bool writeBootloaderRequest(uint32_t value) {
  enableBackupRegisterWrites();
  bootloaderRequestRegister() = value;
  __DSB();
  return bootloaderRequestRegister() == value;
}

// Starts the ROM bootloader as if BOOT0 had been high at reset. Called only from
// earlyBootHook, right after a system reset and before the Arduino core's own start-up code:
// caches are still off, SysTick is not running and the core runs from HSI, so there is
// almost nothing to undo.
[[noreturn]] void jumpToSystemBootloader() {
  __disable_irq();

  for (size_t index = 0; index < (sizeof(NVIC->ICER) / sizeof(NVIC->ICER[0])); index += 1) {
    NVIC->ICER[index] = 0xFFFFFFFFUL;
    NVIC->ICPR[index] = 0xFFFFFFFFUL;
  }

  // Word 0 of a vector table is the initial stack pointer, word 1 the reset handler.
  const uint32_t *const bootloaderVectors = reinterpret_cast<const uint32_t *>(systemBootloaderAddress);
  const uint32_t bootloaderStackPointer = bootloaderVectors[0];
  const auto bootloaderEntry = reinterpret_cast<void (*)()>(bootloaderVectors[1]);

  SCB->VTOR = systemBootloaderAddress;
  __DSB();
  __ISB();
  __set_MSP(bootloaderStackPointer);
  __enable_irq();
  bootloaderEntry();

  while (true) {
  }
}

void rebootIntoBootloader() {
  if (!writeBootloaderRequest(bootloaderRequestValue)) {
    return;  // The request did not stick; a reset would only restart the application.
  }
  NVIC_SystemReset();
}

void printHex(uint32_t value) {
  Serial.print(F("0x"));
  Serial.print(value, HEX);
}

void printInfo() {
  Serial.println(F("gdh usb-cdc bench test"));
  Serial.print(F("  unique ID: "));
  Serial.print(HAL_GetUIDw2(), HEX);
  Serial.print('-');
  Serial.print(HAL_GetUIDw1(), HEX);
  Serial.print('-');
  Serial.println(HAL_GetUIDw0(), HEX);
  Serial.print(F("  ROM bootloader ID: "));
  printHex(*reinterpret_cast<const volatile uint8_t *>(bootloaderIdAddress));
  Serial.println(F(" (0x93 = V9.3, PWR_CR3 lock fixed)"));
  Serial.print(F("  PWR_CR3 at SystemClock_Config: "));
  printHex(powerControl3BeforeSupplyConfig);
#if defined(PWR_CR3_SCUEN)
  // LDO-only parts (H723/H733): SCUEN reads 1 until the first supply write since power-on.
  Serial.print((powerControl3BeforeSupplyConfig & PWR_CR3_SCUEN) != 0U
                   ? F(" (not yet written)")
                   : F(" (already written: by ExitRun0Mode if USE_PWR_* is defined)"));
#endif
  Serial.println();
  Serial.print(F("  PWR_CR3 now: "));
  printHex(PWR->CR3);
  Serial.println();
  Serial.print(F("  supply config: HAL "));
  Serial.print(supplyConfigStatus == HAL_OK ? F("OK") : F("ERROR"));
  Serial.println(supplyConfigApplied ? F(", read back as requested")
                                     : F(", NOT APPLIED (read back differs; power-cycle)"));
  Serial.print(F("  since power-on: "));
  Serial.print(applicationStartCount());
  Serial.print(F(" application starts, "));
  Serial.print(bootloaderJumpCount());
  Serial.println(F(" jumps to the ROM bootloader"));
  Serial.print(F("  reset cause at this start (RCC_RSR): "));
  printHex(resetCauseAtLatestStart());
  Serial.println();
  Serial.print(F("  core clock: "));
  Serial.print(HAL_RCC_GetSysClockFreq() / 1000000UL);
  Serial.println(F(" MHz"));
  Serial.print(F("  uptime: "));
  Serial.print(millis() / 1000UL);
  Serial.println(F(" s"));
}

void handleLine(const char *line) {
  if (strcmp(line, "info") == 0) {
    printInfo();
  } else if (strcmp(line, "bootloader") == 0) {
    Serial.println(F("rebooting into the ROM DFU bootloader"));
    Serial.flush();
    delay(50);
    rebootIntoBootloader();
    Serial.println(F("FAILED: the bootloader request did not stick in the backup register"));
  } else if (strcmp(line, "help") == 0) {
    Serial.println(F("commands: info, bootloader, help; anything else is echoed back"));
  } else {
    Serial.print(F("echo: "));
    Serial.println(line);
  }
}

void readHost() {
  while (Serial.available() > 0) {
    const char received = static_cast<char>(Serial.read());
    if (received == '\r' || received == '\n') {
      if (lineLength > 0) {
        lineBuffer[lineLength] = '\0';
        handleLine(lineBuffer);
        lineLength = 0;
      }
    } else if (lineLength < lineBufferLength - 1) {
      lineBuffer[lineLength] = received;
      lineLength += 1;
    }
  }
}

// Runs from .preinit_array: after the startup code has set up RAM and SystemInit has run,
// but before any C++ constructor, so before the Arduino core's premain (caches, interrupt
// priority grouping) and HAL_Init (SysTick). The chip is as reset left it.
//
// The request is cleared, and the clear read back, before the jump. If it stayed set, every
// start of the application (including the bootloader's own jump to it after an upload)
// would land in the bootloader again; with a VBAT cell even a power cycle would not end
// that loop. A clear that does not stick therefore cancels the jump.
void earlyBootHook() {
  enableBackupRegisterWrites();
  applicationStartCount() = applicationStartCount() + 1U;
  resetCauseAtLatestStart() = RCC->RSR;
  SET_BIT(RCC->RSR, RCC_RSR_RMVF);

  if (bootloaderRequestRegister() == bootloaderRequestValue) {
    if (writeBootloaderRequest(0)) {
      bootloaderJumpCount() = bootloaderJumpCount() + 1U;
      jumpToSystemBootloader();
    }
  }
}

__attribute__((section(".preinit_array"), used)) void (*const earlyBootHookEntry)() = earlyBootHook;

}  // namespace

// Replaces the Nucleo variant's clock setup. That one runs the PLL from HSE bypass, which is
// the ST-LINK's 8 MHz MCO output: with the ST-LINK on a charger, or on a board with no
// ST-LINK, that clock is not guaranteed. This setup uses only on-chip oscillators: HSI
// (64 MHz) through PLL1 for the core, and HSI48 trimmed by the CRS from USB start-of-frame
// packets for USB. It is the STM32duino generic H723 clock setup, less the SDMMC clock.
extern "C" void SystemClock_Config(void) {
  RCC_OscInitTypeDef oscillatorInit = {};
  RCC_ClkInitTypeDef clockInit = {};
  RCC_PeriphCLKInitTypeDef peripheralClockInit = {};
  RCC_CRSInitTypeDef clockRecoveryInit = {};

  // HAL's status alone is not enough: on SMPS parts, if the locked value equals the reset
  // value, HAL writes, the write is ignored, and HAL still returns OK. Read it back.
  powerControl3BeforeSupplyConfig = PWR->CR3;
  supplyConfigStatus = HAL_PWREx_ConfigSupply(requestedSupplyConfig);
  supplyConfigApplied = (PWR->CR3 & PWR_SUPPLY_CONFIG_MASK) == requestedSupplyConfig;
  __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE0);
  while (!__HAL_PWR_GET_FLAG(PWR_FLAG_VOSRDY)) {
  }

  // HSI 64 MHz / M 4 = 16 MHz PLL input; x N 34 = 544 MHz VCO; / P 1 = 544 MHz core.
  oscillatorInit.OscillatorType = RCC_OSCILLATORTYPE_HSI48 | RCC_OSCILLATORTYPE_HSI;
  oscillatorInit.HSIState = RCC_HSI_DIV1;
  oscillatorInit.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
  oscillatorInit.HSI48State = RCC_HSI48_ON;
  oscillatorInit.PLL.PLLState = RCC_PLL_ON;
  oscillatorInit.PLL.PLLSource = RCC_PLLSOURCE_HSI;
  oscillatorInit.PLL.PLLM = 4;
  oscillatorInit.PLL.PLLN = 34;
  oscillatorInit.PLL.PLLP = 1;
  oscillatorInit.PLL.PLLQ = 4;
  oscillatorInit.PLL.PLLR = 2;
  oscillatorInit.PLL.PLLRGE = RCC_PLL1VCIRANGE_3;
  oscillatorInit.PLL.PLLVCOSEL = RCC_PLL1VCOWIDE;
  oscillatorInit.PLL.PLLFRACN = 0;
  if (HAL_RCC_OscConfig(&oscillatorInit) != HAL_OK) {
    Error_Handler();
  }

  clockInit.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 |
                        RCC_CLOCKTYPE_PCLK2 | RCC_CLOCKTYPE_D3PCLK1 | RCC_CLOCKTYPE_D1PCLK1;
  clockInit.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  clockInit.SYSCLKDivider = RCC_SYSCLK_DIV1;
  clockInit.AHBCLKDivider = RCC_HCLK_DIV2;
  clockInit.APB3CLKDivider = RCC_APB3_DIV2;
  clockInit.APB1CLKDivider = RCC_APB1_DIV2;
  clockInit.APB2CLKDivider = RCC_APB2_DIV2;
  clockInit.APB4CLKDivider = RCC_APB4_DIV2;
  if (HAL_RCC_ClockConfig(&clockInit, FLASH_LATENCY_3) != HAL_OK) {
    Error_Handler();
  }

  peripheralClockInit.PeriphClockSelection = RCC_PERIPHCLK_USB;
  peripheralClockInit.UsbClockSelection = RCC_USBCLKSOURCE_HSI48;
  if (HAL_RCCEx_PeriphCLKConfig(&peripheralClockInit) != HAL_OK) {
    Error_Handler();
  }

  // HSI48 alone is +/-3 % or so; USB full speed needs +/-0.25 %. The clock recovery system
  // trims HSI48 against the host's 1 kHz start-of-frame packets.
  __HAL_RCC_CRS_CLK_ENABLE();
  clockRecoveryInit.Prescaler = RCC_CRS_SYNC_DIV1;
  clockRecoveryInit.Source = RCC_CRS_SYNC_SOURCE_USB1;
  clockRecoveryInit.ReloadValue = RCC_CRS_RELOADVALUE_DEFAULT;
  clockRecoveryInit.ErrorLimitValue = RCC_CRS_ERRORLIMIT_DEFAULT;
  clockRecoveryInit.Polarity = RCC_CRS_SYNC_POLARITY_RISING;
  clockRecoveryInit.HSI48CalibrationValue = RCC_CRS_HSI48CALIBRATION_DEFAULT;
  HAL_RCCEx_CRSConfig(&clockRecoveryInit);
}

void setup() {
  pinMode(LED_GREEN, OUTPUT);
  Serial.begin(115200);  // The baud rate means nothing to USB CDC; kept for the monitor.
}

void loop() {
  const uint32_t now = millis();
  if (now - lastHeartbeatMilliseconds >= heartbeatPeriodMilliseconds) {
    lastHeartbeatMilliseconds = now;
    digitalToggle(LED_GREEN);
  }

  // 1200-baud touch: the host set 1200 baud and has dropped DTR (closed the port).
  if (Serial.baud() == bootloaderTouchBaud && !Serial.dtr()) {
    rebootIntoBootloader();
  }

  readHost();
}
