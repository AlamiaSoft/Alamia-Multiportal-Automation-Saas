# Route Placeholder: TravelDocs USA (`traveldocs-usa`)

**Provider:** `traveldocs` *(independent from `vfs` and `gvc`)*  
**Status:** Ready for Discovery Studio capture (do not assume VFS Lift API patterns).

## Capture Checklist
1. Reload updated `apps/discovery-studio/extension/dist` in `chrome://extensions`.
2. Tag session: `traveldocs-usa, pilot, sanitized`.
3. Record authorized workflow from login through MFA/security questions, MRV fee/profile, and calendar availability screen (stop before irreversible scheduling or payment).
4. Run analyzer:
   ```powershell
   python apps/discovery-studio/analyzer/src/reconstruct.py <exported.discovery-package.json> -o domains/visa-appointments/research/traveldocs-usa/workflow-spec.json --report domains/visa-appointments/research/traveldocs-usa/analysis-report.md
   ```
