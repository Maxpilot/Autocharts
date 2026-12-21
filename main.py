"""
Autocharts - Background script for Falcon BMS

Author: Max [Falconeers]

Build with (pyinstaller must be installed):
   "pyinstaller --onefile --name autocharts main.py"
Prerequisite: AudioDeviceCmdlets must be installed:
   "Install-Module -Name AudioDeviceCmdlets -Scope CurrentUser"
"""

import json
import configparser
import time
from pathlib import Path
import shutil
from PIL import Image, ImageGrab
from briefing_to_kneeboard import build_pdf
import subprocess
import ctypes
from ctypes import wintypes

WM_HOTKEY = 0x0312
HOTKEY_ID = 1
VK_F4 = 0x73

headset_out = ""
headset_in = ""
vr_out = ""
vr_in = ""

def searchbriefing():
    global mode
    mode = "parsing"
    print(mode + " ...\n")
    chartspraesent = ['', '']

    with open(briefingfile, "r", encoding="cp1252", errors="replace") as f:
        for zeile in f:
            wortliste = zeile.split()

            if len(wortliste) >= 3:
                if wortliste[0] == "Dep":
                    if wortliste[1] == "Ground:":
                        departure = wortliste[2]
                        changecharts("departure", departure)
                        chartspraesent[0] = departure
                elif wortliste[0] == "Arr":
                    if wortliste[1] == "Ground:":
                        arrival = wortliste[2]
                        if arrival not in chartspraesent:
                            changecharts("arrival", arrival)
                            chartspraesent[1] = arrival
                elif wortliste[0] == "Alt":
                    if wortliste[1] == "Ground:":
                        alternate = wortliste[2]
                        if alternate not in chartspraesent:
                            changecharts("alternate", alternate)

    if theater == "korea":
        datachartzerlegen(falcon_main + 'Data\\TerrData\\Objects\\KoreaObj\\7997.dds')
    elif theater == "balkan":
        datachartzerlegen(falcon_main + 'Data\\Add-On Balkans\\Terrdata\\objects\\KoreaObj\\7997.dds')
    elif theater == "hellas":
        datachartzerlegen(falcon_main + 'Data\\Add-On Hellas\\Terrdata\\objects\\KoreaObj\\7997.dds')

    try:
        build_pdf(
            briefing,
            okb_kneeboard + 'briefing.pdf',
        )

    except Exception as exc:

        print()
        print("Fehler beim Erstellen der Briefingdatei")
        print(exc)
        print()

    bullseye = okb_kneeboard + 'bullseye.png'

    try:
        bild = ImageGrab.grabclipboard()

        if not isinstance(bild, Image.Image):
            raise ValueError("Kein Bild (Karte mit Bullseye) in der Zwischenablage gefunden.")

        bild.save(bullseye, "PNG")
        print(f"Bild erfolgreich gespeichert: {bullseye}")

    except Exception as e:
        print(f"Fehler beim Speichern des Bildes: {e}")


def changecharts(agency, town):
    global mode
    global theater
    mode = "change charts"
    print(mode + ' ' + agency + ' to ' + town + '\n')
    portlaenge = len(town) + 1

    for port in airports:
        if port.name == town or port.name.startswith(town + " "):
            if agency == "departure":
                clear_directory(okb_departure)
                copy_recursive(charts / port, okb_departure)
                theater = port.parts[0]
                print(theater)
            elif agency == "arrival":
                clear_directory(okb_arrival)
                copy_recursive(charts / port, okb_arrival)
            elif agency == "alternate":
                clear_directory(okb_alternate)
                copy_recursive(charts / port, okb_alternate)


def list_directories(root_dir):
    root = Path(root_dir)
    return [p.relative_to(root) for p in root.rglob("*") if p.is_dir()]


def clear_directory(directory):
    """Löscht alle Inhalte im Verzeichnis, behält aber das Verzeichnis selbst."""
    directory = Path(directory)
    for item in sorted(directory.rglob("*"), reverse=True):
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            item.rmdir()


def copy_recursive(src, dst):
    """
    Copies all files and subdirectories from src to dst.
    src and dst should be Path objects or strings.
    """
    src = Path(src)
    dst = Path(dst)

    for item in src.rglob("*"):
        target = dst / item.relative_to(src)
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            shutil.copy2(item, target)


def datachartzerlegen(dds_path):
    global mode
    mode = "creating datacard"
    print(mode + " ...\n")
    """
    Reads a DDS file, splits it horizontally into two halves,
    scales each half by a factor of 1.2 in width, and saves them as PNG files.

    :param dds_path: Path to the DDS file
    :param output_prefix: Prefix for the output files
    """
    # DDS einlesen
    im = Image.open(dds_path)
    width, height = im.size
    half_width = width // 2

    # Hälften ausschneiden
    left_half = im.crop((0, 0, half_width, height))
    right_half = im.crop((half_width, 0, width, height))

    halves = [left_half, right_half]

    # Breite skalieren (Faktor 1.2)
    scaled_halves = []
    for i, tile in enumerate(halves):
        new_width = int(tile.width * 1.2)
        new_height = tile.height  # Höhe bleibt gleich
        scaled = tile.resize((new_width, new_height), Image.LANCZOS)
        scaled_halves.append(scaled)

        # Als PNG speichern
        if i == 0:
            datei = 'links'
        else:
            datei = 'rechts'
        output_path = okb_datacard + f"{datei}.png"
        scaled.save(output_path)
        print(f"Gespeichert: {output_path}\n")


def kill_all_instances(name):
    """Terminate all instances of a process and wait until none are still running."""
    try:
        # Versucht alle Instanzen zu beenden (/F = erzwingen, /IM = nach Name)
        subprocess.run(["taskkill", "/F", "/IM", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"Error terminating {name}: {e}")

    # Sicherstellen, dass wirklich nichts mehr läuft
    while True:
        try:
            output = subprocess.check_output(["tasklist", "/FI", f"IMAGENAME eq {name}"], text=True)
            if name.lower() not in output.lower():
                break  # Prozess ist weg
        except subprocess.CalledProcessError:
            break
        time.sleep(0.2)


def start_process(path):
    """Restarts the process."""
    print(f"Starte {path} ...")
    return subprocess.Popen([path])


def update_audio_devices():

    global headset_out, headset_in, vr_out, vr_in

    # Audiogeräte mit PowerShell auslesen
    ps_command = """
    Import-Module AudioDeviceCmdlets -ErrorAction Stop

    Get-AudioDevice -List | ForEach-Object {
        [PSCustomObject]@{
            Name = $_.Name
            ID   = $_.ID
        }
    } | ConvertTo-Json -Compress
    """

    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_command],
            capture_output=True,
            text=True,
            check=True
        )

        devices = json.loads(result.stdout)

        if isinstance(devices, dict):
            devices = [devices]

    except Exception as e:
        print(f"Fehler beim Auslesen der Audiogeräte: {e}")
        return False

    # Gerätenamen und Zielvariablen
    device_names = {
        "headset_out": headset_out_name,
        "headset_in": headset_in_name,
        "vr_out": vr_out_name,
        "vr_in": vr_in_name
    }

    # IDs ermitteln
    audio_ids = {}

    for variable, device_name in device_names.items():

        device = next(
            (d for d in devices if d["Name"] == device_name),
            None
        )

        if device is None:
            print(f"FEHLER: Audiogerät nicht gefunden: {device_name}")
            return False

        audio_ids[variable] = device["ID"]

    # IDs den Python-Variablen zuweisen
    headset_out = audio_ids["headset_out"]
    headset_in = audio_ids["headset_in"]
    vr_out = audio_ids["vr_out"]
    vr_in = audio_ids["vr_in"]

    print("Audiogeräte erfolgreich erkannt.")

    return True


def check_audio_devices():
    ps = """
    Import-Module AudioDeviceCmdlets

    Get-AudioDevice -List | ForEach-Object {
        "$($_.ID)|$($_.Name)|$($_.Type)"
    }
    """

    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            ps,
        ],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Failed to load AudioDeviceCmdlets:\n" + result.stderr.strip()
        )

    devices = {}

    for line in result.stdout.splitlines():
        parts = line.split("|", 2)

        if len(parts) == 3:
            device_id, name, device_type = parts
            devices[device_id] = (name, device_type)

    expected = [
        ("Headset Output", headset_out, "Playback"),
        ("Headset Input", headset_in, "Recording"),
        ("VR Output", vr_out, "Playback"),
        ("VR Input", vr_in, "Recording"),
    ]

    print("Audio-Devices:")
    missing = False

    for label, device_id, expected_type in expected:
        device = devices.get(device_id)

        if device is None:
            print(f"  ✗ {label}")
            missing = True
        elif device[1] != expected_type:
            print(f"  ✗ {label} (wrong type: {device[1]})")
            missing = True
        else:
            print(f"  ✓ {label}: {device[0]}")

    if missing:
        raise RuntimeError("At least one required audio device is missing.")

    print("Audio-Devices: OK\n")


def toggle_audio():
    ps = f"""
    Add-Type -AssemblyName System.Speech
    Import-Module AudioDeviceCmdlets

    $speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer

    $current = (Get-AudioDevice -Playback).ID

    if ($current -eq '{vr_out}') {{
        $target = 'Headset'
        $output = '{headset_out}'
        $input  = '{headset_in}'
    }}
    else {{
        $target = 'VR'
        $output = '{vr_out}'
        $input  = '{vr_in}'
    }}

    $speaker.Speak("Audio output switching to $target")

    Set-AudioDevice -ID $output
    Set-AudioDevice -ID $input

    $speaker.Speak("Audio output switched to $target")
    """

    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            ps
        ],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW
    )


if __name__ == "__main__":
    config = configparser.ConfigParser()
    config.read('autocharts.ini')
    falcon_main = config['Directories']['Falcon_main']
    charts = config['Directories']['Charts']
    okb_main = config['Directories']['OpenKneeboard_main']
    okb_exe = 'OpenKneeboardApp.exe'
    okb = okb_main + okb_exe
    okb_kneeboard = config['Directories']['OKB_Knee']
    # headset_out = config['audio']['HS_out'].lower()
    # headset_in = config['audio']['HS_in'].lower()
    # vr_out = config['audio']['VR_out'].lower()
    # vr_in = config['audio']['VR_in'].lower()
    headset_out_name = config['audioDeviceNames']['HS_out_name']
    headset_in_name = config['audioDeviceNames']['HS_in_name']
    vr_out_name = config['audioDeviceNames']['VR_out_name']
    vr_in_name = config['audioDeviceNames']['VR_in_name']
    okb_departure = okb_kneeboard + "departure\\"
    okb_arrival = okb_kneeboard + "arrival\\"
    okb_alternate = okb_kneeboard + "alternate\\"
    okb_datacard = okb_kneeboard + "wdp\\"
    briefing = falcon_main + "User\\Briefings\\briefing.txt"
    briefingfile = Path(briefing)
    airports = list_directories(Path(charts))

    # print(airports)
    # print(headset_out)
    # print(headset_in)
    # print(vr_out)
    # print(vr_in)

    headset_out = ""
    headset_in = ""
    vr_out = ""
    vr_in = ""

    mode = "parsing charts"
    lastchangedate = briefingfile.stat().st_mtime
    # lastchangedate = watchfile.stat().st_mtime
    theater = "korea"
    # print(lastchangedate)

    # Initialisierung der Standard Ein- Ausgabegeraete Umschaltung
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, HOTKEY_ID, 0, VK_F4):
        raise RuntimeError("Failed to register F4.")
    print("F4 Hotkey registered for audio device switching.\n")

    update_audio_devices()
    check_audio_devices()

    while True:
        msg = wintypes.MSG()

        # Polling for Hotkeys
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                # Bei F4: Standard Ein- und Ausgabegeraete umschalten
                toggle_audio()

        # Ueberwachen der Briefing Datei
        if mode != "watching":
            mode = "watching"
            print(mode + " ...\n")
        newchangedate = briefingfile.stat().st_mtime
        # Bei Aenderung:
        # Charts in Openkneemap aktualisieren
        # Briefing in Openkneemap aktualisieren
        # WDP in Openkneemap aktualisieren
        if newchangedate != lastchangedate:
            kill_all_instances(okb_exe)
            searchbriefing()
            lastchangedate = newchangedate
            start_process(okb)
            print('changed\n')
        time.sleep(1)
