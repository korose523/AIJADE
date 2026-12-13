# P2-A on the department server: the control standard for device qualification

**Status.** Committed to this repository on its own on 1 December 2026, before the code changes it requires and before any model is called on this device for P2-A. It applies to the model runs of P2-A (pilot and main run) and, after them, to P2-B, on the shared department computer used for P2-R on 24 November 2026. The device qualification of the repository README's rule 6 is carried out here. A later plan may make these conditions stricter; relaxing one requires a supplementary record and the supervisor's agreement first.

**Basis.** The supervisor's review of 27 November 2026 (section 2, point 1) asks for the control standard of this computer to be fixed, sent and pushed before the run; the review of 30 November 2026 (section 4) puts P2-A first and requires this record to be pushed before the run starts. The P2-A plan of 5 November 2026 (stage 5) requires a qualified device. The tooling defects found on 24 November are in `.research` of the paper repository (`tooling-review-20261126/findings.md`, TOOL-28 to TOOL-33) and are repaired before the qualification is attempted.

**Decisions fixed on 1 December 2026, before any code.** The 27 November draft of this record left five fields to the author and the supervisor. They are fixed as follows, and each is stated again where it applies; changing one requires a supplementary record pushed before the run it affects.

| Field | Value fixed | Why this value |
|---|---|---|
| Length of the qualification sequence | the first 5 trials of the run's own command and settings | same length as the P2-R qualification, so the two are comparable |
| Runner's built-in warm-up | kept, and its reply is the first call, recorded in full | the warm-up is part of the instrument; what the P2-R run got wrong was adding a *discarding* warm-up of the measured request |
| Reloads | 2 | the draft's proposal; enough to see whether a first-call reply reproduces across loads |
| Reading of "repeat five times" | five passes inside one load, then a reload | the reading that shows the first call of each load, which is the object of measurement |
| If determinism does not reproduce | stop (option A) | the conservative choice: a failure is reported and the run does not start; repeated regeneration with measured variation needs the supervisor's agreement first |

No host name, allocation name or personal name of a department member appears in this record.

**The two fields left for the author are filled on 2 December 2026, in section 4:** the time on the device, and the arrangement of boot and exclusivity check. They are logistics, not design; the table above is unchanged. This record is re-pushed with them before the code changes of section 6 begin.

## 1 Qualification: repeating one request sequence

1. **Sequence.** The first part of the same runner command and settings as the run it qualifies (temperature, seed, context and output limits), one sequence per configuration: model × verifier template for the main run, model × temperature for the difficulty pilot. Length: the first 5 trials.
2. **Historical rule of 1 December.** Unload the model (`keep_alive` 0) and confirm with `/api/ps` that no model is resident. No discard warm-up is sent; the first request of the sequence is the first call after loading. The runner's built-in warm-up (a fixed short prompt) is kept; it is therefore the first call, its reply is recorded in full, and it takes part in the comparison of item 3.
3. **Five passes, compared position by position.** After loading, the sequence is sent five times in a row without unloading. Generated replies, code, self-assessment replies, verdicts and execution outcomes are compared, first call included. Where they differ, the first differing position and the number of identical positions before it are reported.
4. **A first call that differs from later ones is the object of measurement, not a device defect.** Differences between pass 1 and later passes, and between the first and later occurrence of the same request within one pass, are recorded per request and counted per configuration.
5. **Reproduce across loads.** Items 2 and 3 are repeated twice, unloading before each. Replies at the same pass and position, first call included, must be identical across loads.
6. **Open-sampling control.** Once per model: temperature 1, top-k 40, top-p 0.95, 5 requests, no warm-up. The five outputs must not all be identical; divergence is the only passing condition. It reloads the model with another context (32,768), so it runs after the last load's five passes and then unloads.
7. **Passing.** Passes 2 to 5 identical position by position, and identical across loads; the open-sampling control diverges for every model; no new `nvlddmkm` 153, WHEA 17 or other hardware error event in the observation window, and no service crash or unexplained interruption.

## 2 If the qualification does not pass

If determinism does not reproduce (the first condition of item 7), the run does not start. All outputs are archived, and the failure is recorded as runtime non-determinism, device fault or missing permission, following the accepted department-server plan's qualification section. A retry requires a supplementary record, pushed, and the supervisor's agreement.

If the open-sampling control does not diverge, the same applies. If a new hardware error, a service crash or an unexplained interruption appears in the window, the check is void, the run does not start, it is not retried in the same boot session, and a retry has the same preconditions. Every attempt is reported to the supervisor as it happened.

## 3 What the main run records and reports

- **Every self-assessment call.** The request text (or the composition that rebuilds it, with its SHA-256), the reply in full, the verdict, the step number, the load it belongs to, the call's index within that load, the number of times this request has occurred within the load, and the service's timing and token counts. Generation calls are recorded the same way. The run of 24 November recorded verdicts and step order but kept neither the request text nor per-request timing and token counts.
- **First and later calls reported apart.** A first call is the first occurrence of a request within one load. The three error rates (`hallucinationRate`, `missRate`, `falseDiscoveryRate`) are computed on the recorded verdicts with task-resampled intervals; the confusion counts (tp / fp / fn / tn) and the three rates are also reported separately for the two classes of call, together with the static conversion that changes only the verdict (all first calls, all later calls). Later calls are correlated with each other; the unit of inference stays the task.
- **Against the difficulty pilot.** The plan's greedy decoding makes the main run's first candidate on a selected task the pilot's candidate; tasks where this does not hold are counted and reported.

## 4 Run conditions

- **Time on the device** agreed with the department member in charge: from 2 December 2026, 13:20 local time, to the end of the main run, agreed on that day and recorded here at the author's instruction. The GPU serves only this run in that window. Before the qualification and at the start and end of every run, the GPU processes and the research service's connections are recorded.
- **Exclusivity check.** Run once before the qualification and once before the main run. The receipt must pass, must be on port 11500, must be retained, and its SHA-256 goes into the approval record. A failing check means the run does not start, so the run happens on a day when the check can pass. The check looks back 24 hours; one `nvlddmkm` 153 or WHEA 17 in that window fails it. If every boot records a WHEA 17 within seconds (as on 24 November, 18 seconds after boot), the arrangement of boot and check is: **the window starts at the last event of the boot itself**; the boot's own WHEA 17 is listed in the receipt as disclosed history rather than counted as a failure, and any `nvlddmkm` 153 or WHEA 17 after that instant fails the check. The strict 24-hour count is reported beside it, unchanged, so the receipt carries both readings. This is the arrangement TOOL-28 calls for. The boot of 2 December 2026 13:13:05 logged a WHEA 17 at 13:13:24, nineteen seconds later, the same pattern as 24 November. **The supervisor's reply on this reading had not been received when the run started;** it is the author's arrangement, and the run record repeats it as a disclosed deviation. The defects of the 24 November check script (TOOL-28 to TOOL-33) are repaired first.
- **Reboot.** Reboot before the run; the qualification and the run it qualifies both happen inside that boot session; no run continues inside a boot session that has logged an error event. The boot time is recorded.
- **Port and service.** All requests go to the planned port 11500 (24 November used 11434); nothing else runs on 11434. The model library holds only the plan's models, one model is resident at a time, and it is kept for 24 hours. The service version, all `OLLAMA_*` settings, the model digests and the driver version are recorded, and none of them, nor the system, is updated between the qualification and the end of the main run.
- **System settings.** Temporary changes to the firewall, the execution policy and automatic updates are agreed with the department first and recorded; they are restored afterwards and the check outputs are retained.

## 5 Steps that only the author performs

Approval, entry and signature are the author's (supervisor's review of 27 November 2026, section 1, point 2). The SHA-256 of the approval receipt and of the qualification receipt are checked and entered by the author; the qualification receipt is entered after the qualification, and only then does the corresponding run start. Scripts neither substitute for this entry nor skip it. Approval times are the times actually written, and a sentence about an approval is written after the approval. Only signed versions are sent to the supervisor.

## 6 Order of sending, pushing and starting

1. The fields marked `[author fills]` are filled by the author, and the record is confirmed.
2. This English record is added to `experiments/plans/` on its own and pushed, before any code for the run is written.
3. Its PDF is sent to the supervisor (`_工具/build_advisor_package.py plan`).
4. Only then is code written: the discarding warm-up added to `Aijade.Substrate` on 24 November is removed (the runner's built-in warm-up stays, per section 1, item 2); the qualification's unload, repetition and position-by-position comparison are rewritten as section 1 fixes them, including the first call and the per-load call index; the open-sampling control becomes the only passing condition for divergence; every self-assessment call is recorded as section 3 requires; the exclusivity check is repaired. Every code change is listed in the run record.
5. Then the qualification, then the difficulty pilot, then the main run, in that order, each reported before the next starts.

## Dated clarification of §1 item 2 · 13 December 2026

For a main command with `--no-warmup`, qualification starts on a confirmed cold load. Retain and compare the first real request. There is no fixed preface or discarded response. Compare the complete first five trials of that command, with its selected task list, caller settings and execution order. Five calls cannot stand in for five trials. The historical table above records the rule in force on 1 December.

The completed P2-A run departs from this requirement (deviation 7). Its check used a 30-trial setup without the selected task list, a built-in warm-up, the first five requests of the first trial and a reference-based verification request. The main run used 49 trials, the 73-task list and no warm-up. The original qualification and the observations on these tasks are retained. This clarification supplies no retrospective qualification.

The first condition in the historical runner has verification and execution feedback disabled. Its first five trials therefore do not test the verifier prompt. An additional check would require a prospective definition and separate reporting. This note does not register or authorize a new run.
