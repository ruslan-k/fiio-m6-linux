"""Verify the audited production SCSC MIB without inventing an overlay path.

mgt.c passes wlan/wlan.hcf to mx140_file_request_conf, which prefixes
base_dir/firmware_variant/conf. The stock read-only /system already contains
that file. A flat /system/etc/wifi/wlan.hcf is not this driver's input.
"""
import hashlib

WLAN_HCF_PATH = 'system/etc/wifi/mx140/conf/wlan/wlan.hcf'
WLAN_HCF_SHA256 = '91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342'
WLAN_HCF_SIZE = 2348
SYSTEM_MOUNT_OPTIONS = 'ro,noload,nosuid,nodev,noexec'


def load_stock_hcf(path):
    data = path.read_bytes()
    if len(data) != WLAN_HCF_SIZE or hashlib.sha256(data).hexdigest() != WLAN_HCF_SHA256:
        raise ValueError('stock wlan.hcf differs from the audited copy')
    return data
