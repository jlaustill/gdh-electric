"""Run dfu-util and judge the result by what it reports, not only by its exit code.

With `-s <address>:leave`, the STM32 ROM bootloader jumps to the new application as soon as
it gets the leave request, so dfu-util's final status read fails and it exits with 74 even
though the download completed. This wrapper passes only when dfu-util reported the download
complete and the sole failure came after the leave request.

Usage: python dfu_upload.py <dfu-util> <dfu-util arguments...>
"""

import subprocess
import sys

DOWNLOAD_COMPLETE = "File downloaded successfully"
LEAVE_SUBMITTED = "Submitting leave request..."
LEAVE_STATUS_ERROR = "Error during download get_status"


def main():
    result = subprocess.run(sys.argv[1:], capture_output=True, text=True)
    output = result.stdout + result.stderr
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)

    if result.returncode == 0:
        return 0
    after_leave = output.split(LEAVE_SUBMITTED, 1)[1] if LEAVE_SUBMITTED in output else ""
    if DOWNLOAD_COMPLETE in output and LEAVE_STATUS_ERROR in after_leave:
        print("Download complete; the status error after the leave request is expected "
              "(the bootloader already jumped to the application)")
        return 0
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
