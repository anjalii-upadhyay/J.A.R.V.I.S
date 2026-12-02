# Project check
description: Git status and the latest test results of a project, with what needs attention.
asks for: the project name

## Steps
1. Git status [level 0]: Get the project's git status with git_status: branch, ahead or behind, changed and new files, last commit.
2. Tests [level 0]: Read the last test results with test_results. If there are none for this project and the owner asked for a fresh run, start them with the run_tests action (the owner is asked first); the result arrives later as its own alert.
3. Report [level 0]: Write a short report from the earlier steps: is the project clean, what changed, do the tests pass, and the one thing to look at next.
