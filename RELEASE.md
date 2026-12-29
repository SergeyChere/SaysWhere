# Making a release

1. Set the version in `sayswhere/__init__.py`, and see that the tests on GitHub are green.
2. Push a tag with the same version, `v0.2.0`. `.github/workflows/release.yml` builds a program on each system, tries it there
   (`tests/built.py`), and puts the four files into a draft of a release. Without a tag it only builds and tries them: when a
   pull request touches the building, or when it is started by hand on the page "Actions". The page of such a run keeps the
   files for two weeks.
3. Take the files from the draft and open each on a computer without Python. Then publish the draft.

In a public repository GitHub also keeps a record of the code from which each file was built:
`gh attestation verify FILE --repo SergeyChere/sayswhere`.

## Signing

The files are not signed, so Windows and macOS warn whoever opens them. What it takes to end that:

- **macOS**: membership in the Apple Developer Program, a certificate "Developer ID Application", then in
  `packaging/sayswhere.spec` the name of the certificate as `codesign_identity` of `EXE`, and after the build `xcrun notarytool
  submit FILE.dmg --wait` and `xcrun stapler staple FILE.dmg`.
- **Windows**: a package for the Microsoft Store is signed by the Store, and it installs without a warning. A certificate of
  one's own does not end the warnings at once.

The certificate and the passwords belong into the secrets of the repository, never into its files.
