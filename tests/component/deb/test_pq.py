#
# (C) 2017 Guido Günther <agx@sigxcpu.org>
#
#    This program is free software; you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation; either version 2 of the License, or
#    (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with this program; if not, please see
#    <http://www.gnu.org/licenses/>

import os

from tests.component import (ComponentTestBase)

from tests.component.deb import DEB_TEST_DATA_DIR
from tests.component.deb.fixtures import RepoFixtures

from gbp.scripts.pq import main as pq
from gbp.scripts.import_dsc import main as import_dsc


class TestPq(ComponentTestBase):
    """Test gbp pq"""

    def _test_pq(self, repo, action, opts=[]):
        args = ['arg0', action] + opts
        os.chdir(os.path.abspath(repo.path))
        ret = pq(args)
        assert ret == 0, "Running gbp pq %s failed" % action

    @RepoFixtures.quilt30()
    def test_rebase_import(self, repo):
        """Test that rebase imports patches first"""
        assert repo.branch == "master"
        assert repo.has_branch("patch-queue/master") is False
        self._test_pq(repo, "rebase")
        assert repo.has_branch("patch-queue/master") is True

    @RepoFixtures.quilt30()
    def test_switch_import(self, repo):
        """Test that switch imports patches first"""
        assert repo.branch == "master"
        assert repo.has_branch("patch-queue/master") is False
        self._test_pq(repo, "switch")
        assert repo.has_branch("patch-queue/master") is True

    @RepoFixtures.quilt30()
    def test_empty_cycle(self, repo):
        assert repo.has_branch("patch-queue/master") is False
        assert repo.branch == "master"
        self._test_pq(repo, "import")
        assert repo.has_branch("patch-queue/master") is True
        assert repo.branch == "patch-queue/master"
        self._test_pq(repo, "rebase")
        assert repo.branch == "patch-queue/master"
        self._test_pq(repo, "export")
        assert repo.has_branch("patch-queue/master") is True
        assert repo.branch == "master"
        self._test_pq(repo, "drop")
        assert repo.has_branch("patch-queue/master") is False

    @RepoFixtures.quilt30()
    def test_rename(self, repo):
        patch = os.path.join(repo.path, 'debian/patches/0001-Rename.patch')

        # gbp's behavior should override the user's configuration.
        repo.set_config('diff.renames', 'false')
        self._test_pq(repo, 'import')
        repo.rename_file('configure.ac', 'renamed')
        repo.commit_all("Rename")
        self._test_pq(repo, 'export')
        self.assertTrue(
            os.path.exists(patch))
        # Check the file was renamed, not removed and added
        with open(patch) as f:
            p = f.read()
        self.assertTrue('rename from' in p)
        self.assertTrue('rename to' in p)

    @RepoFixtures.quilt30()
    def test_copy(self, repo):
        patch = os.path.join(repo.path, 'debian/patches/0001-Copy.patch')

        # gbp's behavior should override the user's configuration.
        repo.set_config('diff.renames', 'false')
        self._test_pq(repo, 'import')
        with (open(os.path.join(repo.path, 'configure.ac'), mode='rb') as fin,
              open(os.path.join(repo.path, 'copied'), mode='wb') as fout):
            fout.write(fin.read())
        repo.add_files(['copied'])
        repo.commit_all("Copy")
        self._test_pq(repo, 'export')
        self.assertTrue(os.path.exists(patch))
        with open(patch) as f:
            p = f.read()
        self.assertTrue('copy from' in p)
        self.assertTrue('copy to' in p)

    @staticmethod
    def _dsc_name(pkg, version, dir):
        return os.path.join(DEB_TEST_DATA_DIR,
                            dir,
                            '%s_%s.dsc' % (pkg, version))

    @staticmethod
    def _append_patch(repo, name, contents):
        with open(os.path.join(repo.path, 'debian/patches/series'), 'a') as series_file:
            series_file.write(f'{name}.patch\n')

        with open(os.path.join(repo.path, f'debian/patches/{name}.patch'), 'w') as patch:
            patch.write(contents)

        repo.add_files(f'debian/patches/{name}.patch')
        repo.commit_files(msg=f'Add patch: {name}.patch',
                          files=['debian/patches/series',
                                 f'debian/patches/{name}.patch'])

    @RepoFixtures.quilt30()
    def test_import(self, repo):
        pkg = "hello-debhelper"
        dsc = self._dsc_name(pkg, "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0
        self._test_pq(repo, "import")

        author, subject = repo.get_head_author_subject()
        assert author == "Santiago Vila <sanvila@debian.org>"
        assert subject == "Modified doc/Makefile.in to avoid " "/usr/share/info/dir.gz"

        self._test_pq(repo, 'switch')

        self._append_patch(repo, 'foo', '''\
Author: Mr. T. St <t@example.com>
Description: Short DEP-3 description
 Long DEP-3 description
 .
 Continued
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''')
        self._test_pq(repo, 'import', ['--force'])

        author, subject = repo.get_head_author_subject()
        assert subject == "Short DEP-3 description"
        assert author == '"Mr. T. St" <t@example.com>'

    @RepoFixtures.quilt30()
    def test_review(self, repo):
        """Test reviewing a single patch against its upstream commit"""
        dsc = self._dsc_name("hello-debhelper", "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0
        upstream_sha = repo.rev_parse('upstream')
        self._append_patch(repo, 'foo', '''\
Author: Mr. T. St <t@example.com>
Description: Foo patch
Origin: upstream, https://git.example.com/example/foo.git/commit/?id=%s
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''' % upstream_sha)
        self._test_pq(repo, 'import')
        self._test_pq(repo, 'review', [repo.head])

    @RepoFixtures.quilt30()
    def test_review_range(self, repo):
        """Test reviewing a range of patches against their upstream commits"""
        dsc = self._dsc_name("hello-debhelper", "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0
        up_start = repo.rev_parse('upstream')
        up_end = repo.head
        self._append_patch(repo, 'foo', '''\
Author: Mr. T. St <t@example.com>
Description: Foo patch
Origin: upstream, https://github.com/example/foo/commit/%s
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''' % up_start[:7])
        self._append_patch(repo, 'bar', '''\
Author: Mr. T. St <t@example.com>
Description: Bar patch
Origin: backport, commit:%s
--- /dev/null
+++ b/bar
@@ -0,0 +1 @@
+bar
''' % up_end)
        self._test_pq(repo, 'import')
        pq_start = repo.rev_parse('HEAD~1')
        pq_end = repo.head
        self._test_pq(repo, 'review', [pq_start, pq_end])

    @RepoFixtures.quilt30()
    def test_review_cherry_picked(self, repo):
        """Test reviewing a patch cherry-picked with git cherry-pick -x"""
        dsc = self._dsc_name("hello-debhelper", "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0
        upstream_sha = repo.rev_parse('upstream')
        self._append_patch(repo, 'foo', '''\
From: Mr. T. St <t@example.com>
Subject: Foo patch

(cherry picked from commit %s)
---
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''' % upstream_sha)
        self._test_pq(repo, 'import')
        assert f'(cherry picked from commit {upstream_sha})' in \
            repo.get_commit_info('HEAD')['body']
        self._test_pq(repo, 'review', [repo.head])

    @RepoFixtures.quilt30()
    def test_review_no_origin(self, repo):
        """Test that reviewing a commit without an Origin header fails"""
        dsc = self._dsc_name("hello-debhelper", "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0
        self._append_patch(repo, 'foo', '''\
Author: Mr. T. St <t@example.com>
Description: Foo patch
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''')
        self._test_pq(repo, 'import')
        os.chdir(os.path.abspath(repo.path))
        ret = pq(['arg0', 'review', repo.head])
        assert ret == 1, "Running gbp pq review should have failed"

    @RepoFixtures.quilt30()
    def test_import_poor_dep3_behaviour(self, repo):
        """Demonstrate the issues with the current DEP-3 support"""

        pkg = "hello-debhelper"
        dsc = self._dsc_name(pkg, "2.6-2", "dsc-3.0")
        assert import_dsc(["arg0", dsc]) == 0

        self._append_patch(repo, 'foo', '''\
Author: Mr. T. St <t@example.com>
Description: A very long description with wrapp-
  ing to increase readability in the file, which
  is currently split into a short and long description.
Origin: https://twitter.com/MrT/status/941789967361097728
Forwarded: not-needed
--- /dev/null
+++ b/foo
@@ -0,0 +1 @@
+foo
''')
        self._test_pq(repo, 'import', ['--force'])

        _, subject = repo.get_head_author_subject()
        assert subject == "A very long description with wrapp-"

        self._test_pq(repo, 'export')

        relevant_parts_of_patch = ''
        with open('debian/patches/foo.patch') as patch_file:
            for line in patch_file:
                # skip the date as it's currently set to now(),
                # not a deterministic value
                if line.startswith('Date: '):
                    continue

                # stop reading after the main part of the description;
                # i.e. ignore the bit that git(1) fully controls.
                if line.startswith('---'):
                    break

                relevant_parts_of_patch += line

        assert (
            relevant_parts_of_patch == """\
From: "Mr. T. St" <t@example.com>
Subject: A very long description with wrapp-

Origin: https://twitter.com/MrT/status/941789967361097728
Forwarded: not-needed

 ing to increase readability in the file, which
 is currently split into a short and long description.
"""
        )
