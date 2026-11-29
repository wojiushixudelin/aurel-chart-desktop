# Code signing policy

Status: application preparation. No signing certificate has been assigned to
this project and no release is represented as SignPath-signed.

Project source and builds are public. Only artifacts built from this repository
will be submitted for signing. Third-party libraries retain their original
upstream signatures or remain unsigned inside the installer; they will not be
re-signed as project-owned code. Dependency sources and licenses are identified
in README and build notices.

Maintainer and proposed author/reviewer/approver: GitHub `wojiushixudelin`.
External contributions require maintainer review. SignPath and GitHub accounts
used for signing must enable multi-factor authentication; enrollment and this
requirement have not yet been verified. A release requires explicit maintainer
approval and a successful build/test. Credentials must not be placed in the
repository or artifacts.

After Foundation approval, the verified organization/project IDs, approvers,
signing workflow and required attribution will be documented here. We will not
claim an issued certificate or bypass approval before that occurs.

Installer signing must include the application executable and Inno Setup's
temporary setup copies and uninstaller, using the compiler's SignTool hook
with SignedUninstaller=yes. Signing just the outer installer is insufficient.

Builds and dependencies must not be modified after signing. Signed artifacts
will be verified and tested with Smart App Control active before being labelled
as installable signed releases.

Application: https://signpath.org/apply
Terms: https://signpath.org/terms
