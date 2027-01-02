# Security Policy

The paired Approval Center reads workspace-scoped metadata. Its history excludes one-shot API conversations, transcript content, credentials and proposed file bodies. The pending preview is bound to the current session, workspace and exact operation. Inspecting an approval history row never restores authority. Permanent file changes remain confined to the app-owned rehearsal workspace. Deleting a linked saved conversation also removes its rehearsal records. Connector and cloud decisions use the existing bounded, process-local audit log. [Approval Center verification](../docs/ui-audit/phase-7.09/README.md).

The independent Phase 6 review exercised paired run access, cross-workspace separation, deletion of run events with their conversation and single-use rehearsal approvals. Progress pages contain run ID, sequence, time and event kind. A second paired tab replaces the first tab’s session. Expiration returns the first tab to pairing and clears desktop state. [Verification scope and limitations](../PHASE6_INDEPENDENT_REVIEW.md)

## Windows local workspace

Phase 3 targets one interactive Windows user, one server process and one explicitly selected local document directory. Start the default server for browsing. Use `--configured` for owner settings or `--rehearsal` for supervised writes in a new temporary directory. The review record includes the permission matrix, test evidence and remaining work. [Phase 3 review record](../PROJECT_MASTER_PLAN.md#phase-3-review-record)

### Saved local data

Saved conversations and selected document indexes are held in an OS-profile SQLite database outside the pinned document workspace. Access uses the same loopback pairing, owner and origin checks. Saved-turn inference uses the local profile. Selecting a document for indexing copies text into the database. Source access and versions are rechecked before returning current evidence. Transcripts are historical. The owner can inspect, export, forget, remove indexed documents or clear workspace history. Protect database backups and exports as local plaintext. [Memory controls](../MEMORY_ARCHITECTURE.md) · [Deletion and recovery](../DATABASE_DESIGN.md)

### Desktop authority in Phase 6

The run, event cursor, conversation ID, client UUID and file intent are identifiers. Every run endpoint still requires current loopback pairing and workspace scope. Re-pairing invalidates outstanding approval receipts. The server checks session authority before dispatch and at inference checkpoints. Events contain fixed progress labels and timestamps. The owner's private SQLite file can contain transcripts, source paths and local rehearsal metadata. Protect it with the same OS account and backup policy as Phase 5 history.

File writes require explicit rehearsal mode. A restartable rehearsal uses an app-created temporary directory selected by UUID and pins its recorded directory identity. The feature accepts no caller-specified write root. Create, edit and rename require a preview, one decision and fresh validation. Permanent deletion remains disabled. The running application and OS account are trusted. A hostile local process writing at the precise filesystem publication boundary is outside this single-user rehearsal guarantee. Numeric status and source reads do not grant write access. [Approval and recovery contracts](../API_REFERENCE.md)

### Verify on Windows

From the repository root, start the API in an interactive PowerShell terminal. Pairing codes are printed only to an interactive terminal. The following profile creates its own empty workspace.

```powershell
Set-Location .\llm-os
.\.venv\Scripts\python.exe server.py --rehearsal
```

Start the frontend in a second terminal using the repository's installed Node 24 dependencies.

```powershell
Set-Location .\os_frontend
npm.cmd run dev
```

Open the local desktop, enter the code and select **Actions**. Preview creating `trial.txt` with text `first`. Approve. Preview replacing the text with `second` and reject. A fresh edit preview will still show `first`. A rename preview displays the current content and destination. Ctrl+C in the server terminal releases the rehearsal directory. [Local desktop](http://127.0.0.1:5173)

For a separate API check, use the most recent terminal code. This pairs a new session, invalidates the previous bearer and clears pending previews. The code expires after ten minutes. Restart the server to obtain a fresh code after expiry.

```powershell
$origin = 'http://127.0.0.1:8000'
$entry = Read-Host 'Terminal pairing code' -AsSecureString
$body = @{ code = [Net.NetworkCredential]::new('', $entry).Password } | ConvertTo-Json
$session = Invoke-RestMethod "$origin/session" -Method Post -Headers @{Origin=$origin} -ContentType 'application/json' -Body $body
$headers = @{Origin=$origin; Authorization="Bearer $($session.token)"}
Remove-Variable entry,body,session
Invoke-RestMethod "$origin/health" -Headers $headers
Invoke-RestMethod "$origin/workspace/files" -Headers $headers
Invoke-RestMethod "$origin/audit" -Headers $headers
Remove-Variable headers
```

To browse synthetic documents, create a dedicated folder and place the sample there before launching the default profile.

```powershell
$sample = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
Set-Content (Join-Path $sample.FullName 'sample.txt') 'Synthetic workspace document'
$env:LLM_OS_WORKSPACE = $sample.FullName
.\.venv\Scripts\python.exe server.py
```

The desktop holds the bearer in tab memory. Refresh requires pairing again. Pairing a second tab revokes the first tab's session and previews. Its next protected request returns it to the pairing screen. Previously displayed text can remain visible until then. Sessions expire after eight hours. Stop the server to revoke all sessions immediately. There is no dedicated logout route. Requests that change state require an exact trusted Origin. The default development origins are `http://127.0.0.1:5173` and `http://localhost:5173`. Programmatic embeddings can set `create_app(trusted_origins=...)` to an explicit set of loopback HTTP origins. Run one worker on loopback. External-facing proxies and multi-worker deployments fall outside this model. [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

### Configuration and optional integrations

The ordinary model endpoint is fixed at `http://127.0.0.1:11434/v1`. The default HTTP profile reads the local model name from `LLM_OS_LOCAL_MODEL`. Configured mode uses the `custom` provider selection. A cloud credential can be saved while the model is offline. Settings returns a presence flag for each credential. Enter a new password in the dedicated field to replace it. Any supplied mask is rejected. Ordinary model patches preserve existing credentials.

On Windows a settings save protects non-default provider, channel and tool sections using current-user DPAPI before writing the temporary JSON file, flushing and replacing the previous file. Old plaintext configuration is accepted and migrated on its next successful save. Existing backups and repository history require separate handling. Hosts without Windows DPAPI refuse writes that require this protection. An encrypted config belongs with its Windows user profile. DPAPI and Credential Manager both fit a local user boundary. DPAPI keeps the protected payload and settings in one atomic replacement. Separate Credential Manager entries would need coordination with the JSON transaction. [Microsoft CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

The optional `mcp` extra enables the bundled no-argument readiness tool. Use **Actions → Enable integration → local-status** on a running agent. The app owns the executable, script, environment, timeout and cleanup. Legacy server definitions stay inactive. Cloud use requires configured mode, an OpenAI key, approval to enable `cloud`, then approval for the exact displayed text of each document. The transfer sends one request to the fixed HTTPS destination and model shown in the preview. Treat a lost response as uncertain delivery. Live cloud billing, availability and account setup were outside verification.

Choose a document-only workspace. Private path and file-type rules recognize common credential stores, links and special files. An arbitrary ordinary text file can contain confidential information. Anyone who controls the Windows account, browser extensions, local model service or Python installation is inside the trust boundary. Application authentication cannot isolate those principals from the owner. A hard crash can leave temporary runtime files. The in-memory audit keeps the latest 512 events and clears on restart. The system provides no durable approval history or recovery guarantee.

### Phase 4 inference failures

Tool visibility is filtered by intent, registration and capability. Every proposed batch is checked before dispatch and the registry authorizes each individual execution. Children keep their pinned read-only boundary. A child-result summary receives an empty tool offer. The model retry loop cannot approve or repeat a document transfer.

For an approved document send, the receipt is consumed before dispatch. A completed upstream reply with a truncation, refusal, empty answer or invalid finish now returns a public inference failure. A lost or undecodable transport result can still mean uncertain delivery. In either case, a further send requires a fresh preview and confirmation. Ordinary inference stays pinned to loopback. The optional cloud evaluation script has five fixed synthetic messages, no file input or tool executor, and separate per-request approval. [Independent security and execution review](../PHASE4_INDEPENDENT_REVIEW.md#execution-failures-and-authority) · [Qualification procedures](evals/README.md)

### Credential migration and recovery

In configured mode, open **Settings**. A migration notice means the saved file contains an unprotected, non-default provider, channel or tool section. Choose **Protect saved settings** to migrate it. A successful ordinary save also performs migration. The explicit action sends `PUT /config` with `{"patch":{}}`. A subsequent `GET /config` reports `migrationRequired: false`. Provider responses disclose presence flags. The password field is cleared on submission. The owner can rotate a key with a new value, or remove a saved key by sending an empty string in its provider patch.

Protection uses Windows current-user DPAPI. The writer protects sensitive sections before staging, flushes the file and replaces the original. A protection or replacement failure preserves the old settings, including any existing key. On an unsupported platform, a write requiring protection fails. An unreadable protected configuration requires the matching Windows user profile or reconfiguration from an independent credential source. Copying the JSON file alone to another PC or Windows account is insufficient as a recovery plan.

After an interruption, inspect migration status in the original account. If it is pending, retry the save. An abrupt exit before replacement can leave a protected `.settings-*.tmp` beside the original. A legacy original can still contain plaintext. A successful migration does not rewrite other copies, backups or historical commits. Credential inputs are present transiently in the submitting browser request and in the server process. Keep developer-tool network captures private. [Persistence implementation](nanobot/config/loader.py)

### Approval outcomes and privacy

The owner sees the target, destination where applicable, exact before/after text, sizes and expiry. A cloud preview also displays the provider, model and full HTTPS endpoint. Only a receipt is accepted for confirmation. Rejection, cancellation, expiry, re-pairing and restart invalidate pending authority. Expiry is checked on use and a 15-second sweep releases idle records. Confirmation consumes the receipt before dispatch. If execution fails, inspect the current file or delivery status before creating a fresh preview. The service cannot reverse an already completed effect. The rehearsal critical section serializes this server's requests. Keep outside writers away from the rehearsal directory during confirmation.

Audit keeps the latest 512 metadata events in RAM. HTTP responses carry a generated `X-Request-ID`. Model and tool events use that request ID. An approval's preview and decision use its generated run ID. An unavailable receipt records the current request's ID without retaining the submitted receipt. Failed cloud delivery or cancellation after dispatch can have an **uncertain** outcome. There is no automatic retry. A 504 can leave local inference running. The admission slot stays occupied until a terminal reply or shutdown. Durable run recovery belongs to Phase 6. Comprehensive provider error classification belongs to Phase 4.

HTTP turns use fresh, transient histories. CLI and gateway conversations can contain private content in their app-owned scratch directories until shutdown. Normal shutdown removes scratch directories and joins the connector and background tasks. A crash can leave local files. In-memory audit and approvals provide no durable evidence after a restart. Confirm device and account recovery before relying on this profile with personal data. [Verified permission matrix](../PROJECT_MASTER_PLAN.md#verified-permission-matrix)

### Independent verification on Windows

From the repository root, use the installed Node 24 dependencies, CPython 3.12 environment and Chrome. These builds use the existing dependency trees. The test runner creates disposable Windows application-data directories and blocks external Python network access. Run the browser tests with local ports 5173, 8000 and 11434 available. The browser fixture supplies its own loopback model. The MCP suite requires a separate Python environment with the core dependencies and the optional MCP extra.

```powershell
$env:NPM_CONFIG_OFFLINE = 'true'
foreach ($project in '.\os_frontend', '.\llm-os\bridge') {
    Push-Location $project
    try {
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "Build failed in $project" }
    } finally { Pop-Location }
}
Push-Location .\llm-os
try {
    foreach ($suite in 'core', 'permissions', 'browser') {
        .\.venv\Scripts\python.exe -I -X utf8 tests\smoke\verify_phase3.py $suite
        if ($LASTEXITCODE -ne 0) { throw "Verification failed in $suite" }
    }
    uv pip check --offline --python .\.venv\Scripts\python.exe
    $wheelOutput = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
    .\.venv\Scripts\python.exe -I -m hatchling build -t wheel -d $wheelOutput
    .\.venv\Scripts\ruff.exe check --no-cache --select E9,F63,F7,F82 .
    .\.venv\Scripts\ruff.exe check --no-cache --statistics .
} finally { Pop-Location }
git diff --check c57b871
```

To verify the real bundled connector, run this from `llm-os` with the MCP-capable environment active. The fixture starts the bundled child, checks its launch environment, calls status, exercises failure and reactivation, and closes the child.

```powershell
python -I -X utf8 tests\smoke\verify_phase3.py mcp
```

To rehearse migration manually, open a fresh PowerShell terminal in `llm-os`. The following session uses a new disposable settings file and an empty document root. Start the local frontend in a second terminal and pair. In Settings, choose **Protect saved settings**, then refresh Settings and verify the migration notice has cleared. Close the test terminal when finished.

```powershell
$trial = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))).FullName
$env:USERPROFILE = $trial
Get-ChildItem Env: | Where-Object { $_.Name -match '^(NANOBOT_|LLM_OS_)' } | Remove-Item
$sampleDocs = (New-Item -ItemType Directory -Path (Join-Path $trial 'documents')).FullName
$settingsDir = (New-Item -ItemType Directory -Path (Join-Path $trial '.nanobot')).FullName
$sampleSettings = @{agents=@{defaults=@{workspace=$sampleDocs}}; providers=@{openai=@{apiKey='synthetic-trial'}}}
[IO.File]::WriteAllText((Join-Path $settingsDir 'config.json'), ($sampleSettings | ConvertTo-Json -Depth 6))
.\.venv\Scripts\python.exe server.py --configured
```

Independent results were 217 backend passes with one optional Matrix skip, 54 focused passes, seven browser/proxy/loopback passes and one real local MCP smoke pass. Both production builds and the offline installed-wheel check passed. Backend-wide Ruff still reports 34 findings. Changed Python files and critical rules passed. [Findings, scope and measured timings](../PROJECT_MASTER_PLAN.md#independent-phase-3-report)

## Paired Settings and model inventory

The operator can inspect Ollama through a fixed backend destination at `http://127.0.0.1:11434`. Inventory uses only tags, process-list and model-description requests. The bounded transport disables redirects and environment proxies. A metadata check has a five-second deadline. Merely opening Settings reads application status. It does not contact a model service. Ordinary desktop inference remains limited to the loopback provider.

The Settings editor submits the revision it read. A conflict requires a fresh read and a deliberate edit. Credentials are write-only. Removing the OpenAI document credential requires confirmation in the UI. Credential status, protected migration, atomic replacement and independent single-document authorization continue to use the Phase 3 mechanisms. The clipboard diagnostic contains a fixed list of version, profile and readiness fields.

A document-directory change requires an existing permitted local directory, backend restart and fresh pairing. The app leaves source documents in place. Workspace-specific database access and approval authority are re-established on startup. [Phase 7.10 verification](../docs/ui-audit/phase-7.10/ACCEPTANCE.md)

## Reporting a Vulnerability

If you discover a security vulnerability in nanobot, please report it by:

1. **DO NOT** open a public GitHub issue
2. Create a private security advisory on GitHub for the repository maintainers.
3. Include:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

We aim to respond to security reports within 48 hours.

<details>
<summary>Original upstream security guidance and historical limitations</summary>

## Security Best Practices

### 1. API Key Management

**CRITICAL**: Never commit API keys to version control.

```bash
# ✅ Good: Store in config file with restricted permissions
chmod 600 ~/.nanobot/config.json

# ❌ Bad: Hardcoding keys in code or committing them
```

**Recommendations:**
- Store API keys in `~/.nanobot/config.json` with file permissions set to `0600`
- Consider using environment variables for sensitive keys
- Use OS keyring/credential manager for production deployments
- Rotate API keys regularly
- Use separate API keys for development and production

### 2. Channel Access Control

**IMPORTANT**: Always configure `allowFrom` lists for production use.

```json
{
  "channels": {
    "telegram": {
      "enabled": true,
      "token": "YOUR_BOT_TOKEN",
      "allowFrom": ["123456789", "987654321"]
    },
    "whatsapp": {
      "enabled": true,
      "allowFrom": ["+1234567890"]
    }
  }
}
```

**Security Notes:**
- In `v0.1.4.post3` and earlier, an empty `allowFrom` allows all users. In newer versions (including source builds), **empty `allowFrom` denies all access** — set `["*"]` to explicitly allow everyone.
- Get your Telegram user ID from `@userinfobot`
- Use full phone numbers with country code for WhatsApp
- Review access logs regularly for unauthorized access attempts

### 3. Shell Command Execution

The `exec` tool can execute shell commands. While dangerous command patterns are blocked, you should:

- ✅ Review all tool usage in agent logs
- ✅ Understand what commands the agent is running
- ✅ Use a dedicated user account with limited privileges
- ✅ Never run nanobot as root
- ❌ Don't disable security checks
- ❌ Don't run on systems with sensitive data without careful review

**Blocked patterns:**
- `rm -rf /` - Root filesystem deletion
- Fork bombs
- Filesystem formatting (`mkfs.*`)
- Raw disk writes
- Other destructive operations

### 4. File System Access

File operations have path traversal protection, but:

- ✅ Run nanobot with a dedicated user account
- ✅ Use filesystem permissions to protect sensitive directories
- ✅ Regularly audit file operations in logs
- ❌ Don't give unrestricted access to sensitive files

### 5. Network Security

**API Calls:**
- All external API calls use HTTPS by default
- Timeouts are configured to prevent hanging requests
- Consider using a firewall to restrict outbound connections if needed

**WhatsApp Bridge:**
- The bridge binds to `127.0.0.1:3001` (localhost only, not accessible from external network)
- Set `bridgeToken` in config to enable shared-secret authentication between Python and Node.js
- Keep authentication data in `~/.nanobot/whatsapp-auth` secure (mode 0700)

### 6. Dependency Security

**Critical**: Keep dependencies updated!

```bash
# Check for vulnerable dependencies
pip install pip-audit
pip-audit

# Update to latest secure versions
pip install --upgrade nanobot-ai
```

For Node.js dependencies (WhatsApp bridge):
```bash
cd bridge
npm audit
npm audit fix
```

**Important Notes:**
- Keep `litellm` updated to the latest version for security fixes
- We've updated `ws` to `>=8.17.1` to fix DoS vulnerability
- Run `pip-audit` or `npm audit` regularly
- Subscribe to security advisories for nanobot and its dependencies

### 7. Production Deployment

For production use:

1. **Isolate the Environment**
   ```bash
   # Run in a container or VM
   docker run --rm -it python:3.11
   pip install nanobot-ai
   ```

2. **Use a Dedicated User**
   ```bash
   sudo useradd -m -s /bin/bash nanobot
   sudo -u nanobot nanobot gateway
   ```

3. **Set Proper Permissions**
   ```bash
   chmod 700 ~/.nanobot
   chmod 600 ~/.nanobot/config.json
   chmod 700 ~/.nanobot/whatsapp-auth
   ```

4. **Enable Logging**
   ```bash
   # Configure log monitoring
   tail -f ~/.nanobot/logs/nanobot.log
   ```

5. **Use Rate Limiting**
   - Configure rate limits on your API providers
   - Monitor usage for anomalies
   - Set spending limits on LLM APIs

6. **Regular Updates**
   ```bash
   # Check for updates weekly
   pip install --upgrade nanobot-ai
   ```

### 8. Development vs Production

**Development:**
- Use separate API keys
- Test with non-sensitive data
- Enable verbose logging
- Use a test Telegram bot

**Production:**
- Use dedicated API keys with spending limits
- Restrict file system access
- Enable audit logging
- Regular security reviews
- Monitor for unusual activity

### 9. Data Privacy

- **Logs may contain sensitive information** - secure log files appropriately
- **LLM providers see your prompts** - review their privacy policies
- **Chat history is stored locally** - protect the `~/.nanobot` directory
- **API keys are in plain text** - use OS keyring for production

### 10. Incident Response

If you suspect a security breach:

1. **Immediately revoke compromised API keys**
2. **Review logs for unauthorized access**
   ```bash
   grep "Access denied" ~/.nanobot/logs/nanobot.log
   ```
3. **Check for unexpected file modifications**
4. **Rotate all credentials**
5. **Update to latest version**
6. **Report the incident** to maintainers

## Security Features

### Built-in Security Controls

✅ **Input Validation**
- Path traversal protection on file operations
- Dangerous command pattern detection
- Input length limits on HTTP requests

✅ **Authentication**
- Allow-list based access control — in `v0.1.4.post3` and earlier empty means allow all; in newer versions empty means deny all (`["*"]` to explicitly allow all)
- Failed authentication attempt logging

✅ **Resource Protection**
- Command execution timeouts (60s default)
- Output truncation (10KB limit)
- HTTP request timeouts (10-30s)

✅ **Secure Communication**
- HTTPS for all external API calls
- TLS for Telegram API
- WhatsApp bridge: localhost-only binding + optional token auth

## Known Limitations

⚠️ **Current Security Limitations:**

1. **No Rate Limiting** - Users can send unlimited messages (add your own if needed)
2. **Plain Text Config** - API keys stored in plain text (use keyring for production)
3. **No Session Management** - No automatic session expiry
4. **Limited Command Filtering** - Only blocks obvious dangerous patterns
5. **No Audit Trail** - Limited security event logging (enhance as needed)

## Security Checklist

Before deploying nanobot:

- [ ] API keys stored securely (not in code)
- [ ] Config file permissions set to 0600
- [ ] `allowFrom` lists configured for all channels
- [ ] Running as non-root user
- [ ] File system permissions properly restricted
- [ ] Dependencies updated to latest secure versions
- [ ] Logs monitored for security events
- [ ] Rate limits configured on API providers
- [ ] Backup and disaster recovery plan in place
- [ ] Security review of custom skills/tools

## Updates

**Last Updated**: 2026-02-03

For the latest security updates and announcements, check:
- GitHub Security Advisories: https://github.com/HKUDS/nanobot/security/advisories
- Release Notes: https://github.com/HKUDS/nanobot/releases

## License

See LICENSE file for details.

</details>

## Single-owner handover

The project owner retained one independently paired local owner. Each successful pairing replaces the backend bearer and owner identifier, invalidates outstanding approval previews and starts a fresh notice history. Tabs share an origin but hold credentials in separate JavaScript memory. The application offers neither shared-token tab access nor separate user accounts. A stale tab can display previously delivered information until it observes a protected 401. A restart also requires fresh pairing. Bearers, terminal codes and approval receipts are unsuitable for inclusion in diagnostics.

A saved conversation and its runs belong to the authorized workspace. Reading a retained receipt requires current authority. An accepted run keeps the original owner's execution checks. A provider call already in flight may take time to return. Its result must pass authorization before it can become a saved answer. Queued work checks the owner before starting the provider. Under a replacement pairing, the former owner's requests receive 401 and the current owner's attempt to reuse an invalidated approval receives 409. [Run-level and on-disk verification](../docs/ui-audit/phase-7.14/JOURNEY_G_REVIEW.md)

## Phase 9 rehearsal decision

The isolated undo experiment tested the boundary between checking a source revision and replacing its pathname. Windows refused replacement while the protected read handle was open. The candidate was rejected. Ordinary document workspaces remain read-only and successful rehearsal edits still require their own owner approval. [Phase 9 evidence](../PHASE9_COMPLETION_REPORT.md)
