# InferOS USB starten

Dieses Paket startet TinyStories Q5 offline auf einem x86-64-PC mit UEFI. Modell, Vokabular und Programm stecken gemeinsam in der EFI-Datei. Internet, Installation und Modell-Download sind beim Start überflüssig.

1. Entpacke `inferos-usb.img.gz`. Prüfe bei Bedarf vorher die SHA-256-Summe in `SHA256SUMS`.
2. Schreibe `inferos-usb.img` mit einem USB-Image-Programm auf einen leeren USB-Stick. Wähle den Stick anhand von Name und Kapazität. Das Schreiben des Abbilds löscht vorhandene Daten auf dem gewählten Stick.
3. Wähle den Stick im einmaligen UEFI-Bootmenü. Die normale Startreihenfolge kann dabei beibehalten werden.
4. Tippe am Prompt einen kurzen englischen Satzanfang und drücke Enter. Enter ohne Eingabe beginnt eine neue Geschichte. Escape fährt die Sitzung am Prompt herunter.
5. Ziehe den Stick nach dem Ausschalten ab und starte den PC wie gewohnt.

Wenn die Firmware bereits von der FAT32-Partition eines USB-Sticks starten kann, lässt sich alternativ der Ordner `EFI` aus dem Paket direkt darauf kopieren. Verwende dafür einen Stick ohne vorhandene Datei `EFI/BOOT/BOOTX64.EFI`.

## Welche PCs sind unterstützt?

Das Image enthält eine unsignierte Anwendung für 64-Bit-UEFI. Ein PC braucht einen USB-Startmodus, eine kompatible UEFI-Konsole und Firmware, die das Image zulässt. Secure-Boot-Durchsetzung, 32-Bit-UEFI, klassisches BIOS und ARM sind mit diesem Paket nicht abgedeckt. Tests laufen mit Intel- und AMD-CPU-Profilen in QEMU. Die Freigabe auf physischen PCs steht noch aus.

Die EFI-Anwendung nutzt die Firmware für Anzeige, Tastatur und Ausschalten. Die Inferenz läuft offline in x86-64-Assembly im Speicher. Die Texteingabe unterstützt druckbares ASCII, bis zu 63 Zeichen pro Prompt.

## Interne SSD und Engram

Die Anwendung enthält keinen Zugriff auf interne Dateisysteme oder Blockgeräte. Sie installiert nichts, speichert keine Prompts und schreibt keine Startreihenfolge. Firmware kann eigene Startprotokolle führen.

TinyStories lädt zusammen mit der Anwendung in den RAM und benötigt während der Generierung keine weiteren USB-Lesezugriffe. Das große Qwen4-Modell mit Engram gehört noch nicht zu diesem Paket. Für dieses Modell ist eine externe USB-SSD der vorgesehene schnelle Speicher. Ein späterer RAM-Cache kann häufig angeforderte Engram-Zeilen halten. Eine temporäre Datei auf einer internen SSD wäre eine separate Option mit ausdrücklicher Freigabe. Bei Stromausfall oder abruptem Abziehen wäre automatisches Löschen nicht garantiert.
