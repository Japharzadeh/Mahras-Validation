# Running validation against the private Mahras source

This repository is public, but the application source and its test suite remain in
`Japharzadeh/Mahras`. The workflow in
`.github/workflows/private-mahras-validation.yml` checks out that private repository
at run time, executes selected native test suites on the registered self-hosted Linux
runner, and publishes only a sanitized summary.

## One-time setup

1. Register a GitHub Actions self-hosted runner for
   `Japharzadeh/Mahras-Validation` with the labels `self-hosted`, `Linux` and
   `X64`.
2. Keep the runner process active on the trusted Linux machine while a job is
   queued or running. Start it from the runner directory with `./run.sh`.
3. In the GitHub account, create a fine-grained personal access token restricted to
   the `Japharzadeh/Mahras` repository.
4. Grant **Contents: Read-only** permission only. Do not grant write, administration,
   workflow, or organization permissions.
5. In **Mahras-Validation → Settings → Secrets and variables → Actions**, add the
   repository secret named `MAHRAS_READ_TOKEN`.
6. First run **Actions → Self-hosted runner smoke test → Run workflow** on
   `main`. Confirm that the job passes and reports synchronized UTC time.
7. Then run **Actions → Private Mahras validation → Run workflow** on `main`.

The token is used only by the checkout action to read the private source. It is not
written to the workflow output, printed, or passed to the test process as an
environment variable. Never put the token in a command line, repository file or
chat message.

## Runner and workflow safety

- The private-source workflow uses only the `self-hosted`, `Linux` and `X64`
  labels and is restricted to the trusted `main` ref.
- The workflow has no pull-request trigger. Do not add one for this public repository
  while it targets a self-hosted machine.
- The smoke test does not check out application code or access repository secrets.
- The runner machine should be dedicated to trusted repository work. Do not run
  untrusted pull-request code on it.
- If the machine is offline, GitHub queues the job until a matching runner connects.

## What runs

The workflow currently groups existing tests from the private source into:

- Solar shadow geometry, terrain integration, solar position and 3D shading.
- PV layout, system design, yield and hourly/component validation.
- Weather-station data, directional wind, Weibull, soiling, historical weather,
  aerodynamic CFD backend and wake cancellation.
- Airfoil BEM, composite failure, progressive damage and turbulence/Reynolds tests.

The workflow uses the tests in the private checkout directly. It does not copy
application modules, test files, fixtures, or private reports into this repository.

## What becomes public and what stays local

Only `public-summary.json` is uploaded as a GitHub Actions artifact. It contains:

- the private source commit SHA;
- run timestamp and workflow run identifier;
- suite-level status and aggregate test/failure/error/skip counts;
- an explicit statement that source code, test names, traces and raw logs were not
  published.

JUnit XML, raw test logs, the private source checkout and intermediate results stay
in the self-hosted runner's local Actions workspace and are not uploaded. Protect
the runner account and its `_work` directory as private data. The workflow does not
commit source files or test output into the public branch.

## Trigger and cadence

- Manual: Actions → Private Mahras validation.
- Scheduled: daily at 02:23 UTC.
- The scheduled run always checks out the current `main` of the private source.
- Both workflows are restricted to the `main` ref.

A public-repository workflow cannot receive private-repository push events by itself.
If immediate validation on every private push is required, add a small dispatch
step in the private repository later; that step should trigger this workflow without
sending source code or test artifacts.

## Scope and limitations

- This is software regression verification, not field validation or certification.
- A failed suite is reported as failed; missing JUnit output is not treated as a pass.
- The runner workflow installs Python 3.12 and its declared Python dependencies.
  Platform-specific desktop rendering, live external-data availability, OpenFOAM
  execution, and hardware acceleration are not claimed as validated by these suites.
- The current runner workflow does not replace the separate numerical-comparison,
  dataset-qualification or experimental-validation packages in this repository.
- Review the test groups when the private suite layout changes.

## Dedicated wind and Wake validation

The workflow at `.github/workflows/wind-wake-validation.yml` also checks out
Japharzadeh/Mahras at `feature/solar-structures` using the same read-only
`MAHRAS_READ_TOKEN` repository secret. It downloads the public PIV dataset,
verifies its published MD5, and then runs analytic checks against the private
production source. When the secret is absent, the workflow still records the
PIV schema but marks source checks as NOT_RUN and exits with a blocked status.
A schema-only run is not a successful model validation.

After the one-time secret setup above, run Actions → Wind and wake validation →
Run workflow. Review the exact private source SHA and every analytic result in
the sanitized artifact before using any validation claim.
