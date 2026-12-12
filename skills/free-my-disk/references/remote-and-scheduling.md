# Remote hosts and scheduled monitoring

A worked SSH example against a remote Linux host, and how to keep a disk check running on a schedule. The safety tiers and the audit workflow are in SKILL.md; this file is the long-form procedure.

## Remote Linux Example

Treat remote servers as production-like Ubuntu/Linux hosts unless the user says otherwise. In examples, replace `my-server` with the actual hostname or SSH config alias.

1. Start read-only and capture host pressure:

```bash
ssh my-server 'df -h /; df -ih /; uname -a; sudo journalctl --disk-usage 2>/dev/null || true; docker system df 2>/dev/null || true'
```

2. Run the Linux audit script:

```bash
ssh my-server 'PROJECT_SCAN=1 bash -s' < scripts/audit_linux_disk.sh
```

3. For a large root filesystem, inspect one level at a time:

```bash
ssh my-server 'sudo du -xhd 1 / 2>/dev/null | sort -h | tail -30'
ssh my-server 'sudo du -xhd 1 /var 2>/dev/null | sort -h | tail -30'
```

4. Clean low-risk server candidates first when asked:

```bash
ssh my-server 'sudo apt-get clean && sudo apt-get autoclean'
ssh my-server 'sudo journalctl --vacuum-time=14d'
ssh my-server 'docker system prune -af && docker builder prune -af && docker system df'
```

Skip `docker volume prune`, `/var/lib/docker/volumes`, database directories, and application data unless the user explicitly accepts losing or rebuilding that data.

## Scheduled Monitoring

Do not create or edit crontab, launchd jobs, systemd timers, or Codex automations unless the user asks for scheduled monitoring or cleanup. Default scheduled jobs to read-only audit/reporting. Do not schedule destructive cleanup commands such as `rm -rf`, `docker system prune`, `docker volume prune`, `apt-get autoremove`, or journal vacuuming unless the user explicitly accepts the exact command, cadence, and impact.

Before adding a schedule, ask concise questions. If an interactive user-input tool such as `AskUserQuestion` or `request_user_input` is available, use it; otherwise ask in chat:

- Target: local macOS, local Linux, or remote SSH host?
- Mode: read-only audit/report only, or user-approved low-risk cleanup?
- Cadence and output: daily/weekly/monthly, preferred time, log path, and alert threshold?

For Linux servers, prefer a report-only crontab entry with absolute paths and a dedicated log directory:

```bash
mkdir -p "$HOME/.local/state/free-my-disk"
crontab -l > /tmp/free-my-disk.cron 2>/dev/null || true
grep -v 'free-my-disk audit' /tmp/free-my-disk.cron > /tmp/free-my-disk.new
printf '0 8 * * * PROJECT_SCAN=1 /absolute/path/to/audit_linux_disk.sh >> "$HOME/.local/state/free-my-disk/audit.log" 2>&1 # free-my-disk audit\n' >> /tmp/free-my-disk.new
crontab /tmp/free-my-disk.new
rm /tmp/free-my-disk.cron /tmp/free-my-disk.new
```

For macOS, prefer scheduled audit logs with `launchd` only if the user wants persistent local scheduling; otherwise run the audit on demand. For remote hosts, install the schedule on the remote host only after confirming the SSH target and where logs should live.
