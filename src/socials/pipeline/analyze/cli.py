"""Command-line entry for `./socials instagram <profile> analyze`: reads the creator's own recent posts (fetched with
Apify, or from a dataset file with --from-file) and scores them against the built-in content rules.
"""
from socials.utils.base_tool import BaseSocialsTool
from socials.pipeline.analyze.analyzer import run_analyze


class InstagramAnalyzeTool(BaseSocialsTool):
    """Parses the analyze flags (--count, --limit, --rerun, --from-file) and calls run_analyze."""
    def __init__(self):
        """Declare the analyze command's arguments."""
        super().__init__(description="Analyze your own posts against the built-in content rules", platform="instagram")
        self.parser.add_argument("--count", type=int, default=20, help="Number of own posts to scrape (default: 20)")
        self.parser.add_argument("--limit", type=int, default=None,
                                 help="Limit Stage 1 context extraction to N posts (for testing)")
        self.parser.add_argument("--rerun", action="store_true",
                                 help="Re-extract context for posts already processed in Stage 1")
        self.parser.add_argument("--from-file", dest="from_file", type=str, default=None,
                                 help="Apify instagram-profile-scraper dataset JSON holding the profile's own posts "
                                      "(default: fetch them now with Apify)")

    def run(self):
        """Analyze the profile's own posts."""
        run_analyze(self.args, self.profile_config)


tool = InstagramAnalyzeTool()
tool.execute()
