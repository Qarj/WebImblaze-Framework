import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree


FRAMEWORK = Path(__file__).resolve().parents[1]
CANARY = FRAMEWORK / "canary/substeps/view_test_result_xml.test"

# wif.pl imports its clock from Time::HiRes at startup.
RUN_AT = """
my $epoch = shift;
local *Time::HiRes::time = sub () { return $epoch };
do './wif.pl';
die $@ || $!;
"""


class PreviousDayLinkTest(unittest.TestCase):
    def check_link(self, start, previous_day):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            reports = work / "reports"
            reports.mkdir()
            shutil.copy(FRAMEWORK / "wif.pl", work)
            for folder in ("lib", "environment_config"):
                shutil.copytree(FRAMEWORK / folder, work / folder)
            (work / "wif.config").write_text(
                "[main]\nenvironment=DEV\ntarget=default\nbatch=dst\n"
                "is_automation_controller=false\n"
                "[path]\nweb_server_address=localhost\n"
                f"web_server_location_full={reports}\n"
                f"webimblaze_location={FRAMEWORK.parent / 'WebImblaze'}\n"
            )

            instant = datetime.fromisoformat(start)
            run = subprocess.run(
                [
                    "perl",
                    "-MTime::HiRes",
                    "-e",
                    RUN_AT,
                    str(int(instant.timestamp())),
                    str(CANARY),
                ],
                cwd=work,
                env={**os.environ, "TZ": "America/New_York"},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout)
            day_folder = reports / "DEV" / instant.strftime("%Y/%m/%d")
            summary = day_folder / "All_Batches/Summary.xml"
            self.assertEqual(
                ElementTree.parse(summary).findtext("channel/link"),
                f"http://localhost/DEV/{previous_day}/All_Batches/Summary.xml",
            )

    def test_after_spring_forward(self):
        self.check_link("2024-03-11T00:30:00-04:00", "2024/03/10")

    def test_late_on_fall_back_day(self):
        self.check_link("2024-11-03T23:30:00-05:00", "2024/11/02")


if __name__ == "__main__":
    unittest.main()
