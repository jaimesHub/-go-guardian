# Security Policy — go-guardian

**Last Updated:** 2026-06-19  
**Status:** ACTIVE  
**Critical Rules:** All developers MUST follow sections marked 🔴 **CRITICAL**

---

## 🔴 CRITICAL: API Key Security

### Rule 1: NEVER Store API Keys in Project Files

**❌ DO NOT:**
- Commit `.env` file to git (even if in `.gitignore`)
- Store `ANTHROPIC_API_KEY` in code, config files, or project directory
- Embed keys in documentation, examples, or comments
- Use placeholder keys like `"sk-ant-xxx..."` in .env or test files

**✅ DO:**
- Store `ANTHROPIC_API_KEY` ONLY in `~/.zshrc` or `~/.bashrc` (home profile)
- Use `os.getenv("ANTHROPIC_API_KEY")` to read from environment (code does this ✓)
- Keep `.env.example` as template WITHOUT real keys
- Rotate keys periodically (every 3-6 months)

### Rule 2: Environment Variable Setup

**Correct Setup:**
```bash
# ~/.zshrc (or ~/.bashrc for bash)
export ANTHROPIC_API_KEY="sk-ant-..."  # Your actual key only

# Never in project directory
# Never in .env file
# Never in git history
```

**Verification (SAFE METHODS):**
```bash
# ✅ Key is loaded (check length only, NOT value)
echo "API key length: $(echo -n $ANTHROPIC_API_KEY | wc -c) chars"  # Should be ~80+ chars

# ✅ Key exists (safe check without displaying)
test -n "$ANTHROPIC_API_KEY" && echo "✅ API key is set" || echo "❌ API key not set"

# ✅ .env does NOT exist in project
test ! -f /Users/khanhdq/Working/go-guardian/.env && echo "✅ No .env file" || echo "❌ .env exists"

# ✅ Not in git
cd /Users/khanhdq/Working/go-guardian
git status | grep -i env  # Should be empty
```

⚠️ **NEVER use:** `grep ANTHROPIC_API_KEY ~/.zshrc` or `cat ~/.zshrc | grep ANTHROPIC_API_KEY`  
These display the full API key value!

### Rule 3: NEVER Echo, Print, Display, or Grep API Keys

**❌ DO NOT:**
```bash
echo "API Key: $ANTHROPIC_API_KEY"  # ❌ EXPOSES KEY
echo "Key prefix: ${ANTHROPIC_API_KEY:0:10}..."  # ❌ STILL RISKY
cat .env  # ❌ SHOWS FULL KEY
grep ANTHROPIC_API_KEY ~/.zshrc  # ❌ DISPLAYS KEY IN OUTPUT
cat ~/.zshrc | grep ANTHROPIC_API_KEY  # ❌ DISPLAYS KEY
```

**✅ DO (SAFE ALTERNATIVES):**
```bash
# Check key EXISTS (without displaying)
test -n "$ANTHROPIC_API_KEY" && echo "✅ API key is set" || echo "❌ API key not set"

# Check length only (without showing value)
echo "Key length: $(echo -n $ANTHROPIC_API_KEY | wc -c) chars"

# Check in shell profile (quiet mode, no output)
grep -q "ANTHROPIC_API_KEY" ~/.zshrc && echo "✅ Found in profile" || echo "❌ Not found"

# Check .zshrc file exists without reading it
test -f ~/.zshrc && echo "✅ Shell profile exists" || echo "❌ Not found"
```

### Rule 4: Code Review for Secrets

**All PRs/commits must satisfy:**
- [ ] No `ANTHROPIC_API_KEY` or API keys in any file
- [ ] No `.env` files committed (check `.gitignore`)
- [ ] No hardcoded API credentials
- [ ] No examples with real keys
- [ ] No logging that includes API key

**Automated Check:**
```bash
# Scan for exposed keys
git diff HEAD | grep -i "sk-ant-" && echo "❌ POTENTIAL KEY EXPOSURE" || echo "✅ Safe"
```

---

## 🔒 General Security Practices

### Credential Scope

| Credential | Storage | Access | Rotation |
|-----------|---------|--------|----------|
| `ANTHROPIC_API_KEY` | `~/.zshrc` | User-only | Every 6 months |
| `.env` | ❌ DON'T USE | — | — |
| Test fixtures | `tests/fixtures/` | Shared (no secrets) | Never |
| GitHub token (if used) | `~/.github/` | User-only | Every 3 months |

### Data Sensitivity Levels

| Level | Data | Handling |
|-------|------|----------|
| 🔴 **CRITICAL** | API keys, tokens, auth | Never log, never commit, env vars only |
| 🟡 **SENSITIVE** | Findings, code diffs | Keep in reports only, not debug logs |
| 🟢 **PUBLIC** | Test results, metrics | Can be logged, shared in reports |

---

## 🛡️ What NOT to Do

### ❌ Security Anti-Patterns

| Anti-Pattern | Why It's Bad | Alternative |
|---|---|---|
| Store secrets in `.env` | Can be committed, exposed to filesystem access | Use `~/.zshrc` (shell profile) |
| Echo secrets for debugging | Leaves traces in shell history, logs | Use `test -n $VAR` to check existence only |
| Hardcode API keys in code | Source code is permanently stored in git history | Always use `os.getenv()` |
| Use same key for dev/prod | Compromise in dev spreads to production | Rotate keys, use separate dev key |
| Never rotate keys | Stale keys → higher compromise risk | Rotate every 6 months |
| Log API responses with headers | Headers contain auth tokens | Strip before logging |
| Share API key in Slack/email | Third-party systems store messages | Only share via 1Password/secure channel |

---

## 🔄 API Key Rotation Procedure

**When:** Every 6 months OR after suspected compromise

**Steps:**

1. **Generate new key:**
   - Go to: https://console.anthropic.com/account/keys
   - Click "Create Key"
   - Save in 1Password or password manager

2. **Update locally:**
   ```bash
   # Edit ~/.zshrc
   nano ~/.zshrc
   # Change: export ANTHROPIC_API_KEY="sk-ant-OLD..."
   # To:     export ANTHROPIC_API_KEY="sk-ant-NEW..."
   
   # Reload shell
   source ~/.zshrc
   
   # Verify new key works
   python3 -c "from go_guardian.config import load_config; print('✅ Config loads')"
   ```

3. **Test new key:**
   ```bash
   cd /Users/khanhdq/Working/go-guardian
   python3 << 'EOF'
   from go_guardian.config import load_config
   from go_guardian.llm.anthropic import AnthropicProvider
   from go_guardian.llm.base import Msg
   
   p = AnthropicProvider(load_config())
   resp = p.complete('Brief.', [Msg(role='user', text='Say: OK')], max_tokens=5)
   print(f'✅ NEW KEY WORKS: {resp.text}')
   EOF
   ```

4. **Revoke old key:**
   - Go to: https://console.anthropic.com/account/keys
   - Find old key, click "Revoke"

5. **Document in DECISIONS.md:**
   ```markdown
   ## [DATE] API Key Rotation
   - Rotated: OLD_KEY_PREFIX... → NEW_KEY_PREFIX...
   - Reason: Periodic rotation / [Security incident]
   - Verified: ✅ New key working
   ```

---

## 🚨 Security Incident Response

### If You Suspect Compromise:

**IMMEDIATE (within 5 min):**
1. ❌ STOP all development
2. 📞 Alert team lead (if applicable)
3. 🔄 Rotate API key (see procedure above)

**SHORT TERM (within 30 min):**
1. Check git history for exposed keys:
   ```bash
   git log -p --all -S "sk-ant-" 2>/dev/null | head -20
   ```
2. If key was committed:
   - Use `git-filter-branch` or `BFG` to remove from history
   - Force push (⚠️ all developers must re-clone)
3. Notify Anthropic support of potential compromise

**LONG TERM (within 1 day):**
1. Post-mortem: How did key get exposed?
2. Update security rules to prevent recurrence
3. Audit all related resources for unauthorized access

### Compromise Checklist:
- [ ] API key rotated
- [ ] Old key revoked
- [ ] Git history checked
- [ ] Team notified
- [ ] Anthropic support contacted (if needed)
- [ ] Post-mortem scheduled
- [ ] Preventive measures implemented

---

## 📋 Security Checklist (Before E5 Eval)

**MUST COMPLETE:**

- [ ] **API Key Rotated**
  ```bash
  # Old key should be revoked
  # Verify: https://console.anthropic.com/account/keys
  ```

- [ ] **No .env in Project**
  ```bash
  ls -la .env 2>/dev/null || echo "✅ No .env file"
  ```

- [ ] **Shell Profile Updated** (safe check)
  ```bash
  grep -q "ANTHROPIC_API_KEY" ~/.zshrc && echo "✅ Found in ~/.zshrc" || echo "❌ Not found"
  # DO NOT use bare grep - it displays the key value!
  ```

- [ ] **Git History Clean**
  ```bash
  git log -p --all -S "sk-ant-" 2>/dev/null | wc -l
  # Should return 0 (no keys in history)
  ```

- [ ] **Code Only Uses os.getenv()**
  ```bash
  grep -r "ANTHROPIC_API_KEY" src/ --include="*.py" | grep -v "os.getenv"
  # Should be empty (no hardcoded keys)
  ```

- [ ] **Test Key Access Works**
  ```bash
  source ~/.zshrc
  python3 -c "import os; print(f'✅ Key set: {len(os.getenv(\"ANTHROPIC_API_KEY\", \"\"))} chars')"
  ```

---

## 👥 Team Responsibilities

### All Developers
- ✅ Follow all 🔴 CRITICAL rules
- ✅ Never commit `.env` files
- ✅ Never echo API keys
- ✅ Report suspicious activity
- ✅ Rotate keys every 6 months

### Code Reviewers
- ✅ Check for hardcoded credentials
- ✅ Check `.gitignore` includes `.env`
- ✅ Scan for `sk-ant-` patterns in diffs
- ✅ Reject PRs with credential exposure

### Project Lead
- ✅ Monitor for compromises
- ✅ Enforce rotation schedule
- ✅ Review security incidents
- ✅ Update this policy as needed

---

## 🔗 References

- **Anthropic API Key Management:** https://console.anthropic.com/account/keys
- **OWASP: Secrets Management:** https://owasp.org/www-community/Sensitive_Data_Exposure
- **Git Security:** https://docs.github.com/en/code-security/secret-scanning
- **1Password:** https://1password.com/ (password manager recommendation)

---

## Policy History

| Date | Change | Reason |
|------|--------|--------|
| 2026-06-19 | Initial creation | Security best practices + API key protection |

---

**Questions?** Contact project lead or security team.  
**Last Audit:** 2026-06-19 (E4 complete)  
**Next Review:** 2026-09-19 (quarterly)
