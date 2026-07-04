# Snapmaker U1 Chamber Temperature Control Extension

Adds chamber temperature support to the Snapmaker U1 by installing a custom Klipper extension and modified printer configuration.

> **Disclaimer**
>
> This project is not affiliated with Snapmaker.
> Installing custom software modifies the printer's operating system and may void your warranty.

## Features

- Chamber temperature support
- Custom Klipper extension
- Persistent installation using Snapmaker OEM overlay
- Survives normal firmware updates (when debug markers are present)

## Requirements

- Snapmaker U1
- SSH enabled
- SCP/SFTP client (WinSCP, FileZilla or scp)

## Installation

### 1. Enable SSH

Enable SSH according to Snapmaker documentation.

Connect:

```bash
ssh lava@<printer-ip>
```

### 2. Prevent automatic file recovery

Create both marker files:

```bash
touch /oem/.debug
touch /oem/printer_data/.fluidd
```

Without these files Snapmaker may restore the original configuration during boot.

### 3. Copy files

Extract this archive.

Copy the contents of the `oem` directory to the printer:

```bash
scp -r oem/* lava@<printer-ip>:/oem/
```

or use WinSCP/FileZilla and copy the contents into `/oem`.

### 4. Verify installation

```bash
ls /oem/overlay/upper/home/lava/klipper/klippy/extras
```

You should see:

```
panda_breath.py
```

### 5. Reboot

```bash
sudo reboot
```

## Updating

Overwrite the installed files with a newer version.

## Uninstall

Delete installed files together with:

```bash
rm /oem/.debug
rm /oem/printer_data/.fluidd
```

Restore the original `printer.cfg` if necessary.

## Troubleshooting

### Files disappear after reboot

Verify:

```
/oem/.debug
```

exists.

### printer.cfg is restored

Verify:

```
/oem/printer_data/.fluidd
```

exists.

### Check Klipper log

```bash
tail -f /tmp/klippy.log
```
