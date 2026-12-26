"""An iLoader folder and an iPhone on USB, as far as scripts/copy_iloader_sign_in.py uses them.

Everything is synthetic and stays on this computer: no iLoader data, device or network is used.
"""
import contextlib
import plistlib
import socket
import ssl
import struct
import subprocess
import threading

IDENTIFIER, BLOB = bytes([5]) * 16, b'blob from the computer'
MAC = '<MacBookPro17,1> <Mac OS X;27.2.1;26B131> <com.apple.AuthKit/1 (com.apple.akd/1.0)>'
AGENT = 'akd/1.0 CFNetwork/3896.200.61 Darwin/27.2.0'
STATE = {'keychain_identifier': IDENTIFIER, 'adi_pb': BLOB}


def iloader_program(major, minor, patch):
    # Rust keeps texts next to each other without separators. Windows reads the version at the end.
    texts = f'https://ani.iloader.app{MAC}{AGENT}\0\0\x8b{MAC}{AGENT}'.encode('latin-1')
    return texts + struct.pack('<4I', 0xFEEF04BD, 0x10000, major << 16 | minor, patch << 16)


PROGRAM = iloader_program(2, 4, 5)


def fake_iloader(folder, settings=b'{}', state=STATE, program=PROGRAM):
    """The arguments of iloader_sign_in for one synthetic installation."""
    if settings is not None:
        (folder / 'preferences.json').write_bytes(settings)
    (folder / 'iloader.exe').write_bytes(program)
    stored = {} if state is None else {'ani_state.iloader': plistlib.dumps(state)}
    return folder, [folder / 'missing.exe', folder / 'iloader.exe'], stored.get


def certificate(folder, name):
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=synthetic', '-days', '2',
                    '-keyout', str(folder / f'{name}.key'), '-out', str(folder / f'{name}.pem')],
                   check=True, capture_output=True, timeout=60)
    return folder / f'{name}.pem', folder / f'{name}.key'


def receive(stream, count):
    data = b''
    while len(data) < count:
        part = stream.recv(count - len(data))
        if not part:
            raise EOFError
        data += part
    return data


class FakePhone:
    """Set an attribute to change what this iPhone does."""
    def __init__(self, own, trusted):
        self.own, self.trusted = own, trusted  # Certificate and key of the iPhone, then of this computer.
        self.paired_with = own[0]  # The iPhone the computer remembers.
        self.devices = [('phone-1', 'USB'), ('phone-1', 'Network')]
        self.pairing, self.session_error, self.service_error, self.folder_error = True, None, None, None
        self.apps = {'com.kdt.livecontainer.TEAM': {'LCBuilderCommit': 'a' * 40}, 'com.example.other': {}}
        self.keeps = None  # How many bytes of a written file survive.
        self.asked, self.files, self.folders, self.streams = [], {}, [], []
        self.server = socket.create_server(('127.0.0.1', 0))
        self.address = self.server.getsockname()
        threading.Thread(target=self.listen, daemon=True).start()

    def close(self):
        # On Linux a waiting accept() would still take one more connection.
        with contextlib.suppress(OSError):
            self.server.shutdown(socket.SHUT_RDWR)
        for stream in [self.server, *self.streams]:
            stream.close()

    def listen(self):
        while True:
            try:
                stream, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(stream,), daemon=True).start()

    def serve(self, stream):
        try:
            self.usb(stream)
        except (EOFError, OSError):
            pass
        finally:
            stream.close()

    def usb(self, stream):
        size, version, kind, tag = struct.unpack('<4I', receive(stream, 16))
        request = plistlib.loads(receive(stream, size - 16))
        assert (version, kind) == (1, 8)
        self.asked.append(request['MessageType'])
        reply = {'MessageType': 'Result', 'Number': 0}
        if request['MessageType'] == 'ListDevices':
            reply = {'DeviceList': [{'DeviceID': number, 'Properties': {'SerialNumber': name, 'ConnectionType': how}}
                                    for number, (name, how) in enumerate(self.devices, 7)]}
        elif request['MessageType'] == 'ReadPairRecord':
            reply = {'MessageType': 'Result', 'Number': 2}
            if self.pairing:
                reply = {'PairRecordData': plistlib.dumps({
                    'HostID': 'host', 'SystemBUID': 'computer', 'HostCertificate': self.trusted[0].read_bytes(),
                    'HostPrivateKey': self.trusted[1].read_bytes(), 'DeviceCertificate': self.paired_with.read_bytes()})}
        elif request['DeviceID'] != 7:
            reply['Number'] = 2
        body = plistlib.dumps(reply)
        stream.sendall(struct.pack('<4I', 16 + len(body), 1, 8, tag) + body)
        if request['MessageType'] == 'Connect' and not reply['Number']:
            {62078: self.lockdown, 1001: self.installed, 1002: self.house}[socket.ntohs(request['PortNumber'])](stream)

    def encrypted(self, stream):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(*self.own)
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(self.trusted[0])
        self.streams.append(context.wrap_socket(stream, server_side=True))
        return self.streams[-1]

    @staticmethod
    def read(stream):
        return plistlib.loads(receive(stream, struct.unpack('>I', receive(stream, 4))[0]))

    @staticmethod
    def write(stream, reply):
        body = plistlib.dumps(reply)
        stream.sendall(struct.pack('>I', len(body)) + body)

    def lockdown(self, stream):
        request = self.read(stream)
        assert (request['Request'], request['HostID'], request['SystemBUID']) == ('StartSession', 'host', 'computer')
        if self.session_error:
            return self.write(stream, {'Error': self.session_error})
        self.write(stream, {'SessionID': 'synthetic', 'EnableSessionSSL': True})
        stream = self.encrypted(stream)
        while True:
            request = self.read(stream)
            self.asked.append(request['Service'])
            port = {'com.apple.mobile.installation_proxy': 1001, 'com.apple.mobile.house_arrest': 1002}[request['Service']]
            self.write(stream, {'Error': self.service_error} if self.service_error else {'Port': port, 'EnableServiceSSL': True})

    def installed(self, stream):
        stream = self.encrypted(stream)
        options = self.read(stream)['ClientOptions']
        self.write(stream, {'LookupResult': {name: {'CFBundleIdentifier': name, **{
            key: value for key, value in app.items() if key in options['ReturnAttributes']}} for name, app in self.apps.items()}})

    def house(self, stream):
        stream = self.encrypted(stream)
        request = self.read(stream)
        self.asked.append((request['Command'], request['Identifier']))
        if self.folder_error:
            return self.write(stream, {'Error': self.folder_error})
        self.write(stream, {'Status': 'Complete'})
        path, expected = None, 0
        while True:
            magic, whole, head, number, operation = struct.unpack('<8s4Q', receive(stream, 40))
            assert (magic, number) == (b'CFA6LPAA', expected)
            expected += 1
            body, data = receive(stream, head - 40), receive(stream, whole - head)
            kind, answer = 1, struct.pack('<Q', 0)
            if operation == 0x09:
                self.folders.append(body.rstrip(b'\0').decode())
            elif operation == 0x0D:
                assert struct.unpack('<Q', body[:8]) == (3,)
                path = body[8:].rstrip(b'\0').decode()
                self.files[path] = b''
                kind, answer = 0x0E, struct.pack('<Q', 41)
            elif operation == 0x10:
                assert body == struct.pack('<Q', 41)
                self.files[path] = data[:self.keeps]
            elif operation == 0x0A:
                name = body.rstrip(b'\0').decode()
                kind, answer = 2, b'st_size\0%d\0st_ifmt\0S_IFREG\0' % len(self.files[name])
            else:
                assert (operation, body) == (0x14, struct.pack('<Q', 41))
            size = 40 + len(answer)
            stream.sendall(struct.pack('<8s4Q', magic, size, 40 if kind == 2 else size, number, kind) + answer)
