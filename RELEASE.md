[SaysWhere](README.md) › Making a release

# Making a release

> **For** whoever looks after the repository.
>
> **Answers** how a version becomes four files that anybody can open, and what signing them would take.

## In short

- A tag such as `v0.2.0` makes GitHub build a program on each system, try it there, and put the files into a draft.
- A person opens each file on a computer without Python, and then publishes the draft.
- The files are not signed yet, so Windows and macOS warn whoever opens them.

## Step by step

1. Set the version in `sayswhere/__init__.py`, and see that the tests on GitHub are green.
2. Push a tag with the same version. `.github/workflows/release.yml` builds the programs, tries them (`tests/end_to_end/built.py`), and
   puts the four files into a draft of a release. Without a tag it only builds and tries them: when a pull request touches the
   building, or when it is started by hand on the page "Actions". The page of such a run keeps the files for two weeks.
3. Take the files from the draft and open each on a computer without Python. Then publish the draft.

In a public repository GitHub also keeps a record of the code from which each file was built:
`gh attestation verify FILE --repo SergeyChere/sayswhere`.

## Signing

What it takes to end the warnings:

- **macOS**: membership in the Apple Developer Program, a certificate "Developer ID Application", then in
  `packaging/sayswhere.spec` the name of the certificate as `codesign_identity` of `EXE`, and after the build `xcrun notarytool
  submit FILE.dmg --wait` and `xcrun stapler staple FILE.dmg`.
- **Windows**: a package for the Microsoft Store is signed by the Store, and it installs without a warning. A certificate of
  one's own does not end the warnings at once.

The certificate and the passwords belong into the secrets of the repository, never into its files.

## Next

- [Changing SaysWhere](CONTRIBUTING.md): what comes before a release.
- [How it is tested](docs/testing.md): what GitHub runs.
- [Reporting a hole](SECURITY.md): which versions get corrections.
