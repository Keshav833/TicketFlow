#!/bin/bash
# Cleanup temporary documentation files before commit

echo "Removing temporary documentation files..."

# Remove all temporary markdown and text documentation files
rm -f PDF_TESTS_IMPROVEMENTS.md
rm -f PDF_TESTS_BEFORE_AFTER.md
rm -f PDF_TESTS_QUICK_REFERENCE.md
rm -f PDF_TESTS_IMPLEMENTATION_SUMMARY.md
rm -f PDF_TESTS_DELIVERY.md
rm -f PDF_TESTS_INDEX.md
rm -f README_PDF_TESTS.md
rm -f PDF_TESTS_APPLIED_FIXES.md
rm -f TEST_FIXES_APPLIED.md
rm -f TEST_FAILURE_ANALYSIS_AND_FIXES.md
rm -f 00_FIX_STATUS.txt
rm -f 00_START_HERE.md
rm -f FIXES_COMPLETE.txt
rm -f TEST_SUMMARY.txt
rm -f IMPLEMENTATION_COMPLETE.txt
rm -f RUN_PDF_TESTS.md
rm -f PDF_TESTS_DELIVERY.md
rm -f CLEANUP_DOCS.sh

echo "Cleanup complete!"
