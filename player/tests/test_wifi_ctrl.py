"""Exercise the shared WPA client with a real Unix-datagram peer."""
import os
import pathlib
import socket
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class WpaControlTest(unittest.TestCase):
    def test_reply_address_needs_no_cross_uid_filesystem_permissions(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            root = pathlib.Path(tmp)
            server_path = str(root / 'wlan0')
            source = (ROOT / 'src/network/wifi/wifi_status.c').read_text().replace(
                '"/var/run/wpa_supplicant/" WIFI_INTERFACE', '"' + server_path + '"')
            (root / 'wifi.c').write_text(source)
            (root / 'main.c').write_text('''#include "wifi_status.h"
#include <string.h>
int main(void) {
    int fd = wifi_wpa_ctrl_open();
    if (fd < 0) return 2;
    char reply[32];
    int ok = wifi_wpa_ctrl_request(fd, "PING", reply, sizeof reply, 1000);
    wifi_wpa_ctrl_close(fd);
    return !ok || strcmp(reply, "PONG\\n");
}
''')
            subprocess.run(['cc', '-D_GNU_SOURCE', '-ffunction-sections', '-fdata-sections',
                            '-I', str(ROOT / 'src/network/wifi'), str(root / 'main.c'),
                            str(root / 'wifi.c'), '-Wl,--gc-sections', '-o', str(root / 'client')], check=True)
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as server:
                server.bind(server_path)
                server.settimeout(3)
                with subprocess.Popen([str(root / 'client')]) as client:
                    data, peer = server.recvfrom(128)
                    self.assertEqual(data, b'PING')
                    server.sendto(b'PONG\n', peer)
                    self.assertEqual(client.wait(timeout=3), 0)
                    self.assertIsInstance(peer, bytes, 'a filesystem socket blocks a different service UID')
                    self.assertTrue(peer.startswith(b'\0'), 'reply endpoint must be Linux-abstract')


if __name__ == '__main__':
    unittest.main()
