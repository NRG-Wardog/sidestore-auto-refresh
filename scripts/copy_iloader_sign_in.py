#!/usr/bin/env python3
"""Copy the sign-in data iLoader uses on this Windows PC to the app on your iPhone.

Apple refuses most new sign-in data but keeps taking data it has accepted before. iLoader
usually has some that was accepted. With a copy of it, the app can sign in like iLoader does.

Connect the iPhone by USB, unlock it, and run:

    py copy_iloader_sign_in.py

It reads that one entry of iLoader and nothing else: no Apple Account, password, session or
certificate. Nothing is sent over the internet, and nothing in iLoader is changed.
"""
import argparse
import base64
import contextlib
import ctypes
import json
import os
import plistlib
import re
import socket
import ssl
import struct
import sys
import tempfile
from pathlib import Path

SERVER = "mac-ani.jkcoxson.com"  # The only one the app uses.
FOLDER = "/Documents/SideStore/Documents"
NAME = "RemoteMacIdentity.json"
USB_SERVICE = ("127.0.0.1", 27015)

# The Mac that iLoader signs in as is part of its program. The data only works with this Mac.
MAC = re.compile(rb"<[A-Za-z0-9,]{3,30}> <Mac OS X;[0-9.]{1,12};[0-9A-Za-z]{1,12}> "
                 rb"<com\.apple\.AuthKit/1 \(com\.apple\.akd/1\.0\)>")
AGENT = re.compile(rb"akd/1\.0 CFNetwork/\d{1,5}(?:\.\d{1,4}){1,2} Darwin/\d{2}\.\d{1,2}\.\d{1,2}")
VERSION = re.compile(rb"\xbd\x04\xef\xfe.{4}(.{8})", re.DOTALL)  # What Windows shows as the file version.


class Stop(Exception):
    """What is wrong and what to do about it, in plain words."""


# iLoader on this PC

def windows_credential(name):
    """One entry of the Windows Credential Manager, or None if there is no such entry."""
    class Credential(ctypes.Structure):
        _fields_ = [("flags", ctypes.c_uint32), ("type", ctypes.c_uint32), ("target", ctypes.c_wchar_p),
                    ("comment", ctypes.c_wchar_p), ("written", ctypes.c_uint32 * 2),
                    ("size", ctypes.c_uint32), ("blob", ctypes.c_void_p)]
    windows = ctypes.WinDLL("advapi32", use_last_error=True)
    windows.CredFree.argtypes = [ctypes.c_void_p]
    entry = ctypes.POINTER(Credential)()
    if not windows.CredReadW(ctypes.c_wchar_p(name), 1, 0, ctypes.byref(entry)):
        if ctypes.get_last_error() == 1168:  # ERROR_NOT_FOUND
            return None
        raise Stop("Windows did not let this program read iLoader's sign-in data.")
    try:
        return ctypes.string_at(entry.contents.blob, entry.contents.size)
    finally:
        windows.CredFree(entry)


def iloader_sign_in(settings, programs, read):
    """iLoader's sign-in data as the file the app reads."""
    try:
        chosen = json.loads((settings / "preferences.json").read_bytes())
    except FileNotFoundError:
        raise Stop("iLoader was not found on this PC. Install it and sign in once, then run this again.") from None
    program = next((path.read_bytes() for path in programs if path.is_file()), b"")
    version, macs, agents = VERSION.search(program), set(MAC.findall(program)), set(AGENT.findall(program))
    if not version or len(macs) != 1 or len(agents) != 1:
        raise Stop("This version of iLoader is not supported yet. Please report its version number.")
    # Version 2.4.6 changed iLoader's own server and forgot what was chosen before.
    if struct.unpack("<2I", version[1]) >= (0x20004, 0x60000):
        chosen = chosen.get("anisetteServer3-2", "ani.iloader.app")
    else:
        chosen = chosen.get("anisetteServer3-1", SERVER)
    if chosen.removeprefix("https://").rstrip("/") != SERVER:
        raise Stop("iLoader uses another server, and the app cannot use sign-in data from there. Choose Jkcoxson in "
                   "iLoader's settings, then sign in there once and run this again. Choose it first: with "
                   "another server, iLoader can replace the data that Apple accepts.")
    stored = read("ani_state.iloader")
    if stored is None:
        raise Stop("iLoader has no sign-in data yet. Sign in with iLoader once, then run this again.")
    state = plistlib.loads(stored)
    identifier, blob = state.get("keychain_identifier"), state.get("adi_pb")
    if not isinstance(identifier, bytes) or len(identifier) != 16 or not isinstance(blob, bytes) or not blob:
        raise Stop("iLoader's sign-in data is not complete. Sign in with iLoader once, then run this again.")
    return json.dumps({
        "format": "ssa-remote-mac-identity", "version": 1, "server": "https://" + SERVER,
        "identifier": base64.b64encode(identifier).decode(), "adi_pb": base64.b64encode(blob).decode(),
        "client_info": macs.pop().decode(), "user_agent": agents.pop().decode()}).encode()


# The iPhone, over USB

def receive(stream, count):
    data = b""
    while len(data) < count:
        part = stream.recv(count - len(data))
        if not part:
            raise ConnectionError("connection closed")
        data += part
    return data


def ask(stream, request):
    """A question to the iPhone and its answer."""
    body = plistlib.dumps(request)
    stream.sendall(struct.pack(">I", len(body)) + body)
    return plistlib.loads(receive(stream, struct.unpack(">I", receive(stream, 4))[0]))


class Phone:
    def __init__(self, address=USB_SERVICE):
        self.address, self.streams = address, []
        devices = {row["Properties"]["SerialNumber"]: row["DeviceID"]
                   for row in self.usb({"MessageType": "ListDevices"})[1].get("DeviceList", [])
                   if row["Properties"].get("ConnectionType") == "USB"}
        if len(devices) != 1:
            raise Stop("No iPhone is connected. Connect it by USB, unlock it and trust this PC." if not devices
                       else "More than one device is connected. Leave only your iPhone connected.")
        (name, self.device), = devices.items()
        record = self.usb({"MessageType": "ReadPairRecord", "PairRecordID": name})[1].get("PairRecordData")
        if not record:
            raise Stop("The iPhone does not trust this PC yet. Unlock it, reconnect it and tap Trust.")
        self.pairing = plistlib.loads(record)
        self.session = self.connect(62078)
        reply = ask(self.session, {"Label": "copy_iloader_sign_in", "Request": "StartSession",
                                   "HostID": self.pairing["HostID"], "SystemBUID": self.pairing["SystemBUID"]})
        if reply.get("Error"):
            raise Stop("The iPhone does not trust this PC any more. Unlock it, reconnect it and tap Trust.")
        if reply.get("EnableSessionSSL"):
            self.session = self.encrypted(self.session)

    def close(self):
        for stream in self.streams:
            stream.close()

    def usb(self, request):
        """Ask Apple's USB service. After "Connect", the same connection leads to the iPhone."""
        try:
            stream = socket.create_connection(self.address, timeout=30)
        except OSError:
            raise Stop("Apple's USB service is not running. Install the Apple Devices app or iTunes "
                       "and connect the iPhone again.") from None
        self.streams.append(stream)
        body = plistlib.dumps({"ProgName": "copy_iloader_sign_in", "ClientVersionString": "1",
                               "kLibUSBMuxVersion": 3, **request})
        stream.sendall(struct.pack("<4I", 16 + len(body), 1, 8, 1) + body)
        return stream, plistlib.loads(receive(stream, struct.unpack("<4I", receive(stream, 16))[0] - 16))

    def connect(self, port):
        stream, reply = self.usb({"MessageType": "Connect", "DeviceID": self.device,
                                  "PortNumber": socket.htons(port)})
        if reply.get("Number") != 0:
            raise ConnectionError("connection refused")
        return stream

    def encrypted(self, stream):
        """Both sides prove who they are with the certificates from when this PC was trusted."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        # The certificate names no host and has no public issuer. It is compared as a whole below.
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        context.set_ciphers("ALL:!aNULL:!eNULL:@SECLEVEL=0")
        with tempfile.TemporaryDirectory() as folder:
            own = Path(folder, "own.pem")
            own.write_bytes(self.pairing["HostCertificate"] + b"\n" + self.pairing["HostPrivateKey"])
            context.load_cert_chain(own)
        stream = context.wrap_socket(stream)
        self.streams.append(stream)
        if stream.getpeercert(True) != ssl.PEM_cert_to_DER_cert(self.pairing["DeviceCertificate"].decode()):
            raise Stop("The connected device is not the iPhone this PC was paired with.")
        return stream

    def service(self, name):
        reply = ask(self.session, {"Request": "StartService", "Service": name})
        if reply.get("Error") == "PasswordProtected":
            raise Stop("The iPhone is locked. Unlock it, then run this again.")
        if reply.get("Error"):
            raise ConnectionError(reply["Error"])
        stream = self.connect(reply["Port"])
        return self.encrypted(stream) if reply.get("EnableServiceSSL") else stream

    def app(self, wanted=None):
        """The one installed app that was built by this project."""
        reply = ask(self.service("com.apple.mobile.installation_proxy"), {"Command": "Lookup", "ClientOptions": {
            "ApplicationType": "User", "ReturnAttributes": ["CFBundleIdentifier", "LCBuilderCommit"]}})
        found = sorted(name for name, app in reply.get("LookupResult", {}).items()
                       if app.get("LCBuilderCommit") and wanted in (None, name))
        if not found:
            raise Stop("The app was not found on the iPhone. Install it first, then run this again.")
        if len(found) > 1:
            raise Stop("The app is installed more than once. Run this again with --app and one of these:\n  "
                       + "\n  ".join(found))
        return found[0]

    def copy(self, app, content):
        stream = self.service("com.apple.mobile.house_arrest")
        if ask(stream, {"Command": "VendDocuments", "Identifier": app}).get("Error"):
            raise Stop("The iPhone did not open the app's folder. Open the app once, then run this again.")
        path = f"{FOLDER}/{NAME}\0".encode()
        number = 0

        def file_request(operation, head, data=b""):
            nonlocal number
            size = 40 + len(head)
            stream.sendall(struct.pack("<8s4Q", b"CFA6LPAA", size + len(data), size, number, operation) + head + data)
            number += 1
            _, whole, _, _, kind = struct.unpack("<8s4Q", receive(stream, 40))
            answer = receive(stream, whole - 40)
            if kind == 1 and any(answer[:8]):
                raise ConnectionError(f"file request {operation} failed with {answer[0]}")
            return answer

        file_request(0x09, FOLDER.encode() + b"\0")  # Create the folder if it is not there yet.
        file = file_request(0x0D, struct.pack("<Q", 3) + path)[:8]
        file_request(0x10, file, content)
        file_request(0x14, file)
        info = file_request(0x0A, path).split(b"\0")
        if dict(zip(info[::2], info[1::2])).get(b"st_size") != str(len(content)).encode():
            raise ConnectionError("the copy is not complete")


def main(arguments=None, read=windows_credential):
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--app", metavar="ID", help="which app, if it is installed more than once")
    options.add_argument("--save", metavar="FOLDER", type=Path,
                         help="put the file in this folder instead of copying it over USB")
    options = options.parse_args(arguments)
    try:
        if read is windows_credential and sys.platform != "win32":
            raise Stop("This program works on Windows only.")
        content = iloader_sign_in(Path(os.environ["APPDATA"], "me.nabdev.iloader"),
                                  [Path(os.environ[place], "iloader", "iloader.exe")
                                   for place in ("LOCALAPPDATA", "ProgramFiles")], read)
        print("1. Found iLoader's sign-in data.")
        if options.save:
            (options.save / NAME).write_bytes(content)
            print(f"2. Saved {options.save / NAME}. Move it to the iPhone with the Files app: On My iPhone > "
                  "LiveContainer > SideStore > Documents. Keep it private and delete it here afterwards.")
        else:
            with contextlib.closing(Phone()) as phone:
                print("2. Found your iPhone.")
                app = phone.app(options.app)
                print("3. Found the app.")
                phone.copy(app, content)
                print("4. Copied.")
        print("\nNow open the app on the iPhone and sign in as usual. The sign-in form says that the data "
              "from your computer is ready.")
        return 0
    except Stop as stop:
        print(f"\n{stop}", file=sys.stderr)
    except (OSError, KeyError, ValueError, struct.error, plistlib.InvalidFileException) as error:
        # Names the kind of problem only: these errors can quote file content.
        reason = str(error) if isinstance(error, ConnectionError) else type(error).__name__
        print(f"\nThe data was not copied ({reason}). Reconnect and unlock the iPhone, then run this again. "
              "If it keeps failing, use --save.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
