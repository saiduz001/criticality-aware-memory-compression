#!/bin/bash
# Resume the critical processes after the RAM dump.
kill -CONT $(pgrep -x 'statemate_rt|powerwindow_rt|darknet') && echo resumed
