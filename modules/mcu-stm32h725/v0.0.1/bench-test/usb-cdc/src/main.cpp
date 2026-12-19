// USB CDC bring-up test for the STM32H72x.
//
// Proves the one-cable path the mcu-stm32h725 module relies on: flash over the ROM
// bootloader's USB DFU, reset into the application, and get a USB serial port back on the
// same connector (PA11/PA12, USB full speed).
//
// The firmware does not wait for a host. A headless node must run with nothing on the
// other end of the cable, so the green LED blinks from power-up whether or not a terminal
// is open.

#include <Arduino.h>

namespace {

constexpr uint32_t heartbeatPeriodMilliseconds = 500;
constexpr size_t lineBufferLength = 80;

char lineBuffer[lineBufferLength];
size_t lineLength = 0;
bool hostWasConnected = false;
uint32_t lastHeartbeatMilliseconds = 0;

void printInfo() {
  Serial.println(F("gdh usb-cdc bench test"));
  Serial.print(F("  unique ID: "));
  Serial.print(HAL_GetUIDw2(), HEX);
  Serial.print('-');
  Serial.print(HAL_GetUIDw1(), HEX);
  Serial.print('-');
  Serial.println(HAL_GetUIDw0(), HEX);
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
  } else if (strcmp(line, "help") == 0) {
    Serial.println(F("commands: info, help; anything else is echoed back"));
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

}  // namespace

// Replaces the Nucleo variant's clock setup. That one runs the PLL from HSE bypass, which is
// the ST-LINK's 8 MHz MCO output: with the ST-LINK on a charger, or on a board with no
// ST-LINK, that clock is not guaranteed. This setup uses only on-chip oscillators: HSI
// (64 MHz) through PLL1 for the core, and HSI48 trimmed by the CRS from USB start-of-frame
// packets for USB. It is the STM32duino generic H723 clock setup, less the SDMMC clock.
//
// The supply setting is specific to the Nucleo-H723ZG, which runs the core from the LDO.
// The mcu-stm32h725 module runs it from the on-chip SMPS and needs a different setting.
extern "C" void SystemClock_Config(void) {
  RCC_OscInitTypeDef oscillatorInit = {};
  RCC_ClkInitTypeDef clockInit = {};
  RCC_PeriphCLKInitTypeDef peripheralClockInit = {};
  RCC_CRSInitTypeDef clockRecoveryInit = {};

  HAL_PWREx_ConfigSupply(PWR_LDO_SUPPLY);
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

  // Serial is true while a terminal holds DTR high, so a newly opened terminal gets the
  // banner without the firmware ever blocking on a host.
  const bool hostConnected = static_cast<bool>(Serial);
  if (hostConnected && !hostWasConnected) {
    printInfo();
    Serial.println(F("type 'help'"));
  }
  hostWasConnected = hostConnected;

  readHost();
}
