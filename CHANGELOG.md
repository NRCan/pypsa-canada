## 0.5.8 (2026-12-04)

### Bug Fixes

- Update postprocess and IDEA outputs conversion
- Changed idea_output to track result_summary so it won't have double values

## 0.5.7 (2026-11-23)

### Bug Fixes

- fixed snapshot weightings after multi index
- fixed snapshot weightings after multi index

## 0.5.6 (2026-11-20)

### Bug Fixes

- config cleanup

## 0.5.5 (2026-11-19)

### Bug Fixes

- Removed add_extra_loads and reordered rep_days rule
- Removed add_extra_loads and changed order of rep days so it won't affect the dispatch model

## 0.5.4 (2026-11-17)

### Bug Fixes

- Fix base load technology preprocess and add SMR p_min_pu value
- Fix base load technology preprocess because p_min_pu column was filled with n/a values instead of 0 which was creating solving error
- Put SMR generator p_min_pu value at 0.2 instead of 0 according to online research

## 0.5.3 (2026-11-12)

### Bug Fixes

- Updated dependencies to add jupyter notebook ipykernel
- Updated dependencies to add jupyter notebook ipykernel

## 0.5.2 (2026-11-12)

### Bug Fixes

- [#2181] transmission map

## 0.5.1 (2026-11-12)

### Bug Fixes

- [#2340] Add configurable carbon-tax exemptions

## 0.5.0 (2026-11-12)

### Features

- Add base_load technology parameter
- Add base_load technology parameter

## 0.4.4 (2026-11-03)

### Bug Fixes

- Implemented pixi within the repo
- Implemented pixi within the repo

## 0.4.3 (2026-11-03)

### Bug Fixes

- Retire units that are forced to run if the “stop_prod” constraint appl...
- Retire units that are forced to run if the “stop_prod” constraint applies to them

## 0.4.2 (2026-10-26)

### Bug Fixes

- Remove scikit learn extra
- Removed scitkit learn extra dependencies

## 0.4.1 (2026-10-22)

### Bug Fixes

- [#2234] split solving workflow

## 0.4.0 (2026-10-21)

### Features

- cambium model

## 0.3.12 (2026-09-25)

### Bug Fixes

- [#2267] added missing params from summary list
- added missing params from summary list

## 0.3.11 (2026-09-18)

### Bug Fixes

- [#2268] implemented old worlkflow summary variable
- implemented old worlkflow summary variable

## 0.3.10 (2026-09-17)

### Bug Fixes

- Add Store, Transformer and Process in drop_inactive_assets function fo...
- Add Store, Transformer and Process in drop_inactive_assets function for dispatch

## 0.3.9 (2026-08-26)

### Bug Fixes

- Don't use costs folder values for generator marginal_cost if static va...
- Don't use costs folder values for generator marginal_cost if static value is defined

## 0.3.8 (2026-08-21)

### Bug Fixes

- Add condition to don't modify initial_SoC and up/down_time_before for...
- Add condition to don't modify initial_SoC and up/down_time_before for first UC period in dispatch
- Update generator generic parameters values based on litterature
- updated carbon tax with May 15, 2026 federal ajdustment (cost in 2022 CAD)

## 0.3.7 (2026-08-14)

### Bug Fixes

- Allow provinces to be exempt from CER

## 0.3.6 (2026-08-07)

### Bug Fixes

- [#2235] UC parameters

## 0.3.5 (2026-08-07)

### Bug Fixes

- [#2232] French readme

## 0.3.4 (2026-08-06)

### Bug Fixes

- fixed benchmark.py causing broken pipe on process error
- fixed benchmark.py causing broken pipe on process error

## 0.3.3 (2026-08-05)

### Bug Fixes

- Moved the marginal cost calculation function from the add_components script t...

## 0.3.2 (2026-07-23)

### Bug Fixes

- Add hook for model-specific constraints

## 0.3.1 (2026-07-06)

### Documentation

- Updated README
- fixed typos

## 0.3.0 (2026-07-03)

## 0.2.28 (2026-06-29)

### Bug Fixes

- Added ALL_DAYS snapshot option
- Added all_days snapshot method

## 0.2.27 (2026-06-26)

### Bug Fixes

- Add environment packages to run PyPSA-Canada-National documentation
- Add environment packages to run PyPSA-Canada-National documentation:

## 0.2.26 (2026-06-25)

### Bug Fixes

- Fix incorrect network map export method AB#2187

## 0.2.25 (2026-06-22)

### Bug Fixes

- Added benmark solve_time
- Added benchmark solve_time

## 0.2.24 (2026-06-19)

### Bug Fixes

- resync gh

## 0.2.23 (2026-06-16)

### Bug Fixes

- Removed hardcoding committable generators for dispatch
- Removed hardcoding committable generators for dispatch

## 0.2.22 (2026-06-12)

### Bug Fixes

- Modify folder path for corridor utilization maps
- Modify folder path for corridor utilization maps

## 0.2.21 (2026-06-12)

### Bug Fixes

- Fixed Update components rule
- Renamed compare_results to create_summary

## 0.2.20 (2026-06-10)

### Bug Fixes

- Removed deprecated postprocessing cli call
- Corrected the CLI command for postprocessing manually

## 0.2.19 (2026-06-09)

### Bug Fixes

- applied E.Sahraie modification to plot corridor map
- applied E.Sahraie modification to plot corridor map

## 0.2.18 (2026-06-05)

### Bug Fixes

- Update minimal example
- Update minimal example

## 0.2.17 (2026-06-04)

### Bug Fixes

- Docs pipeline

## 0.2.16 (2026-06-04)

### Bug Fixes

- Moved pipeline
- Moved pipeline

## 0.2.15 (2026-06-04)

### Bug Fixes

- documentation pipeline
- documentation pipeline

## 0.2.14 (2026-06-03)

### Bug Fixes

- Fix stop_production constraint to be applied on every year equal or superior to the year in parameter
- Fix stop_production constraint to be applied on every year equal or superior to the year in parameter

## 0.2.13 (2026-06-02)

### Bug Fixes

- [#2087] Add load growth forecast option

## 0.2.12 (2026-05-26)

### Bug Fixes

- Fix Transmission flow for idea format
- Change "Region" and "Variable" of Transmission flow for idea format to fix it

## 0.2.11 (2026-05-26)

### Bug Fixes

- [#2052] Added config and log files to run output

## 0.2.10 (2026-05-25)

### Bug Fixes

- Update Code of Conduct
- Update Code of Conduct

## 0.2.9 (2026-05-20)

### Bug Fixes

- Update github pipeline

## 0.2.8 (2026-05-20)

### Bug Fixes

- Remove additionnal costs folder and simplify minimal model config
- Remove additionnal costs folder and simplify minimal model config

## 0.2.7 (2026-05-19)

### Maintenance

- merging github PR#2
- Update README.md to fix typo

## 0.2.6 (2026-05-14)

### Bug Fixes

- Correct investment_periods values
- Correct investment_periods values

## 0.2.5 (2026-05-13)

### Bug Fixes

- Removed npm dependabot
- Removed npm dependabot

## 0.2.4 (2026-05-13)

### Bug Fixes

- Added old canada model in gitignore
- Added old canada model in gitignore

## 0.2.3 (2026-05-13)

### Bug Fixes

- Initial commit

## 0.2.2 (2026-05-13)

### Bug Fixes

- Idea export feature
- fixing idea export format

## 0.2.1 (2026-05-12)

### Bug Fixes

- Rep days methods fixed
- Add a check for kmedoid vre if no solar or wind

## 0.2.0 (2026-05-12)

### Features

- Added post-process graphical visualisation

## 0.1.3 (2026-05-12)

### Bug Fixes

- Carpe_diem & kmedoid_vre functional
- Removed investment periods from snapshot config

## 0.1.2 (2026-05-11)

### Bug Fixes

- Applying Optimal values to Dispatch Network for Storage-units, Stores, Links, Lines and Transformers
- Applying Optimal values to Dispatch Network for Storage-units, Stores, Links, Lines and Transformers

## 0.1.1 (2026-05-07)

### Bug Fixes

- Merged summaries together and added idea export
- Completed postprocess summary + put all outputs together

## 0.1.0 (2026-05-05)

### Bug Fixes

- Removed print causing dag graph generation issues

### Features

- Added postprocessing for provinces

## 0.0.16 (2026-05-04)

### Bug Fixes

- Add hydro storage, buses coordinates and load daily variability in min...
- Add hydro storage with inflow in minimal_model

## 0.0.15 (2026-04-28)

### Bug Fixes

- Set generator snapshot weighting = objective weighting
- Set generator snapshot weighting = objective weighting

## 0.0.14 (2026-04-28)

### Bug Fixes

- [#2025] Representative days refactor + various other fixes

## 0.0.13 (2026-04-22)

### Bug Fixes

- Update pypsa version and remove pandas and xarray pinned versions
- Update pypsa version and remove pandas and xarray pinned versions

## 0.0.12 (2026-04-17)

### Bug Fixes

- Add check for unfeasibilities at end of solve planning
- Add check for unfeasibilities at end of solve planning

## 0.0.11 (2026-04-10)

### Bug Fixes

- [#2022] [#2005] [#2054] Various fixes
- Modified CLI to always recreate the network

## 0.0.10 (2026-04-09)

### Bug Fixes

- Added solver_options + discount rates
- Added discount_rate arg in config file
- Added solver options + linearized options in config file

## 0.0.9 (2026-04-01)

### Maintenance

- Added open source files
- Added open source files

## 0.0.8 (2026-03-26)

### Bug Fixes

- [#1971][#2023] default config + folder structure

## 0.0.7 (2026-03-25)

### Bug Fixes

- Integrate dispatch cer constraint + provinces buses validation
- Integrated dispatch_cer contraints + province buses validation

## 0.0.6 (2026-03-23)

### Bug Fixes

- Copy subsequent years
- redo logic on adding load forecast + doc

## 0.0.5 (2026-03-05)

### Bug Fixes

- Removed components set to committable except for generators
- Removed components set to committable except for generators

## 0.0.4 (2026-02-23)

### Bug Fixes

- Added a test environment variable for quick testing.
- Temporary removing storage from Canada model example

## 0.0.3 (2026-02-20)

### Maintenance

- Updated precommit file & ruff cleanup
- Updated precommit file & ruff cleanup

## 0.0.2 (2026-02-20)

### Maintenance

- Updated Authors
- Updated Authors
