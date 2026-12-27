# MASIE Experiment Studio user guide

## Purpose

MASIE Experiment Studio is a local browser interface for running the existing MASIE C++ simulator. It does not contain a second implementation of the simulation model. All trajectories, model assumptions, random seeds, and policy behavior come from the native MASIE executable.

The dashboard is intended for learning, exploratory research, and internally consistent what-if comparisons. Outputs are not calibrated forecasts or operational infrastructure guidance.

## Start the application

From the repository root, run:

    python app.py

The launcher builds the native executable with CMake if required and starts the local HTTP service. Open:

    http://127.0.0.1:8765

The default listener is loopback-only. Stop the application with Ctrl+C in the terminal.

To select a different build directory or local data directory:

    python app.py --build-dir build --config Release --data-dir data --port 8765

An existing executable can be supplied without rebuilding:

    python app.py --binary build/masie --data-dir data

On Windows, use the actual executable path, for example build\Release\masie.exe.

## Configure an experiment

The experiment builder accepts the following values:

| Field | Available values | Meaning |
| --- | --- | --- |
| Scenario | baseline, growth, stress, recovery | Selects the agent groups, infrastructure assets, shocks and initial conditions. |
| Resilience policy | none, conservation, microgrid, combined, all | Selects no intervention, one built-in policy, both policies, or a matched-seed comparison of all four policies. |
| Simulation ticks | 1-1,000 | Number of discrete time steps in each replication. |
| Replications | 1-100 | Number of Monte Carlo runs per policy. |
| Base seed | Unsigned 64-bit integer | First seed in the consecutive replication sequence. |

The dashboard applies stricter limits than the native CLI to keep interactive requests bounded. The direct CLI remains available for larger experiments.

### Scenario meanings

- **Baseline:** representative groups and moderate essential-service demand.
- **Growth:** population increases by 18% while infrastructure capacity remains unchanged.
- **Stress:** electricity and water disruption, electricity demand surge, and seeded stochastic asset failures.
- **Recovery:** mobility disruption followed by modeled asset recovery.

### Policy meanings

- **None:** control run without an intervention.
- **Conservation:** reduces modeled electricity and water demand during configured ticks.
- **Microgrid:** boosts modeled solar and water-reserve capacity and accelerates grid recovery.
- **Combined:** applies conservation and microgrid actions.
- **All:** runs none, conservation, microgrid and combined using matching replication seed sequences.

Policy magnitudes are illustrative assumptions documented in docs/model-assumptions.md. A better modeled outcome does not establish that an intervention would have the same effect in a real region.

## Run lifecycle

The application returns an experiment identifier and reports one of four states:

- **Queued:** accepted by the local application worker.
- **Running:** the C++ simulator is executing.
- **Completed:** the CSV was created and passed the shared experiment analyzer.
- **Failed:** the process, export, or analyzer reported an error.

Only one experiment may run at a time within a single application process. A second request receives a conflict response rather than launching another CPU-intensive run. The native application enforces a 15-minute timeout and a 128 MiB output limit. If the process is restarted while a run is queued or running, the next startup marks that run as failed with an interruption message.

## Understand the results

The dashboard shows the final-tick mean across replications for:

- Overall service level.
- Population-weighted community wellbeing.
- Population-weighted social trust.
- Electricity, water, mobility and healthcare availability.

The summary table also shows sample standard deviation and 5th/95th percentiles. These are descriptive distributions of simulator outputs, not real-world confidence or prediction intervals.

For the all-policy experiment, use the policy selector to switch the chart and summary table between each policy. The paired delta column reports policy-minus-none mean differences for matching seed/replication pairs. Positive differences mean the metric is higher under that modeled policy; interpretation depends on the metric and the assumptions.

## History and exports

The history table shows the 25 most recent experiments. Select View to restore the experiment summary. Completed experiments provide a Download experiment CSV link.

The CSV remains the original per-tick output from the native simulator and includes scenario, policy, replication, seed and metric columns. It can be analyzed again with:

    python tools/analyze_results.py data/exports/<run-id>.csv --output results/summary.csv

The run catalog and generated exports are stored under the selected data directory. The default directory is data/ in the repository root. The application does not upload these files.

## Limits and current exclusions

- The browser app is single-user and local-only.
- Only one experiment is active per app process.
- The browser UI does not currently support cancelling a running experiment.
- It does not provide accounts, roles, remote authentication, cloud storage, user-defined scenario uploads, or hosted collaboration.
- The direct native CLI supports a larger number of ticks and replications.
- Scenario values remain model assumptions; they are not calibrated against a particular city or infrastructure operator.

For setup and Docker Compose instructions, see docs/deployment.md. For security boundaries, see docs/security.md.


## Reusable experiment templates

The experiment builder can save the current scenario, policy, tick count, replication count and seed as a named template. Choose a saved template and click Load to restore its settings. Saving with the same name updates the existing template. Delete removes only the template, not completed experiment history. Templates are stored in the local SQLite catalog.

## Cancelling an experiment

While an experiment is queued or running, select Cancel run. The application requests termination of the native simulator process and records a cancelled terminal state. Cancelled runs do not expose CSV, bundle or report exports. Completed or failed runs cannot be cancelled. The local application still allows only one active run at a time.

## Comparing historical experiments

In the Matched experiment comparison panel, choose a reference and a candidate policy run. Both must be completed individual-policy runs with the same scenario, tick count, replication count and base seed. MASIE checks that each replication/seed pair exists in both CSVs before calculating candidate-minus-reference deltas.

The comparison shows each policy's mean, paired mean delta, paired standard deviation and paired percentile range. A positive delta means the candidate metric is higher in this model run. It is not evidence of a measured real-world intervention effect.

## Portable experiment bundles

Completed experiments can be exported as a ZIP containing a versioned JSON manifest, the validated summary JSON and the original per-tick CSV. The manifest includes the application version, run configuration, timestamps, bundle format version, CSV byte count and SHA-256 digest.

## Standalone research reports

The HTML research report includes run provenance, configuration, per-policy metrics, paired deltas where available, a source CSV checksum and model limitations. It is self-contained and does not load third-party fonts, JavaScript or chart services. Treat its statistics as descriptive simulation outputs, not calibrated forecasts or operational advice.


## Research annotations and pinned runs

Open a completed run and use the Research annotations panel to save a display label, up to eight tags, notes and a pinned flag. Labels and tags are limited to printable text; notes are limited to 2,000 characters. Annotations are stored locally with the run and are included in multi-run archive metadata. Pinned runs appear first in history.

## Search and paginate experiment history

Use the history controls to filter by scenario, policy, lifecycle status or pinned state. Search matches run IDs, labels, tags and notes. Results are returned in stable pages of 25, with the total result count shown beside Previous/Next controls. Filters are applied on the local SQLite catalog.

## Re-run a previous configuration

Open a run and choose Rerun configuration. MASIE creates a new run using the original scenario, policy, ticks, replication count and seed. The new record stores the source run identifier so a chain of reproduced experiments remains traceable. Re-running does not overwrite the original run or its output.

## Completed history archive

Choose Export completed archive above the history table. The ZIP contains a manifest plus a folder per included completed run, with the original validated CSV and the stored summary JSON. The manifest records run configuration, annotations, source-run lineage, byte sizes and SHA-256 checksums. The archive includes at most the 250 most recent completed runs and rejects uncompressed exports above 256 MiB. Verify the checksums before using transferred files.

## Matched comparison bootstrap interval

Historical comparisons now include a deterministic 95% percentile-bootstrap interval for the paired mean delta. MASIE draws 2,000 resamples from the empirical matched-seed deltas using a seed derived from the compared run IDs and metric. Repeating the same comparison therefore returns the same interval. This is a resampling summary of model outputs, not a calibrated confidence interval for a real-world effect.
