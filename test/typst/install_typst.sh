#!/usr/bin/env bash
# Test gmt --install-typst as far as possible without downloading anything: Since the Typst tests
# only run when typst is available, it must report that and install nothing.
# There is no answer to any question so that it can never start a download.
gmt --install-typst < /dev/null > messages.txt 2>&1 || echo "Returned an error" >> messages.txt
grep -q "is already installed" messages.txt || cat messages.txt > fail
gmt --install-typst=y < /dev/null > y_messages.txt 2>&1 || echo "Did not accept =y" >> fail
gmt --install-typst=maybe < /dev/null > bad_messages.txt 2>&1 && echo "Accepted a bad argument" >> fail
grep -q "Unrecognized option" bad_messages.txt || echo "No message for a bad argument" >> fail
touch fail
