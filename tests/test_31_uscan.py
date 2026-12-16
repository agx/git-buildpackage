
"""Test L{gbp.deb}"""

from . import context  # noqa: F401
from . import testutils

import unittest

from unittest import mock

from gbp.deb.uscan import Uscan


class TestUscan(unittest.TestCase):
    """Test L{gbp.deb.uscan}"""

    uscan_ok = b"""<dehs>
uscan: Newest version of virt-what on remote site is 1.18, local version is 1.15
uscan:    => Newer package available from
      https://people.redhat.com/~rjones/virt-what/files/virt-what-1.18.tar.gz
gpgv: Signature made Mo 31 Jul 2017 11:36:08 ADT
gpgv:                using RSA key 91738F73E1B768A0
gpgv: Good signature from "Richard W.M. Jones <rjones@redhat.com>"
gpgv:                 aka "Richard W.M. Jones <rich@annexia.org>"
<package>virt-what</package>
<debian-uversion>1.15</debian-uversion>
<debian-mangled-uversion>1.15</debian-mangled-uversion>
<upstream-version>1.18</upstream-version>
<upstream-url>https://people.redhat.com/~rjones/virt-what/files/virt-what-1.18.tar.gz</upstream-url>
<status>newer package available</status>
<target>virt-what_1.18.orig.tar.gz</target>
<target-path>../virt-what_1.18.orig.tar.gz</target-path>
<messages>Not downloading, using existing file: virt-what-1.18.tar.gz
</messages>
<messages>Leaving ../virt-what_1.18.orig.tar.gz where it is.
</messages>
</dehs>"""

    @testutils.patch_popen(stdout=uscan_ok, stderr=b'', returncode=0)
    def test_uscan(self, uscan_mock):
        """Test parsing a valid uscan file"""
        uscan = Uscan()
        self.assertTrue(uscan.scan())
        self.assertFalse(uscan.uptodate)
        self.assertEqual(uscan.tarball, '../virt-what_1.18.orig.tar.gz')

    def test_uscan_retry_as_debversion(self):
        """Test that a failed --download-version is retried as --download-debversion"""
        failed = mock.Mock(returncode=1,
                           **{'communicate.return_value': (b'<dehs><errors>uscan: no match</errors></dehs>', b'')})
        ok = mock.Mock(returncode=0,
                       **{'communicate.return_value': (self.uscan_ok, b'')})
        with mock.patch('subprocess.Popen', side_effect=[failed, ok]) as popen:
            uscan = Uscan()
            self.assertTrue(uscan.scan(download_version='1.18-1'))
        self.assertEqual(popen.call_count, 2)
        first, second = [c.args[0] for c in popen.call_args_list]
        self.assertIn('--download-version', first)
        self.assertEqual(second[second.index('--download-debversion') + 1], '1.18-1')
        self.assertNotIn('--download-version', second)
