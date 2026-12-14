"""Base class for the `./socials` command-line tools: common arguments (profile, verbose), loading the
profile's config from the database and its platform properties.
"""
import sys
import argparse

from dotenv import load_dotenv

from socials.db.storage_factory import get_storage
from socials.utils.paths import initialize_directories
from socials.utils.logger_util import _log as log, console

class BaseSocialsTool:
    """Subclass it, add arguments in __init__ and implement run()."""
    def __init__(self, description="Socials CLI Tool", platform=None):
        """Create the argument parser with the common arguments."""
        self.platform = platform
        self.console = console
        self.parser = argparse.ArgumentParser(description=description)
        self.setup_common_args()
        self.args = None
        self.profile = None
        self.profile_props = {}
        self.global_props = {}
        self.verbose = False
        self.browser_profile = None

    def setup_common_args(self):
        self.parser.add_argument("profile", type=str, help="Profile name from profiles.py")
        self.parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
        self.parser.add_argument("--browser-profile", dest="browser_profile", default=None, help="Chromium profile whose cookies yt-dlp reads (defaults to properties.global.browser_profile, then the profile slug)")

    def parse_args(self, args=None):
        """Parse the command line, load the profile's config from the database and exit with a message if the
        profile does not exist.
        """
        self.args = self.parser.parse_args(args if args is not None else sys.argv[1:])
        self.profile = self.args.profile

        scouter_storage = get_storage(self.platform or 'instagram', self.profile, 'scouter', self.verbose)
        self.profile_config = scouter_storage.get_profile_config(self.profile, self.verbose) if scouter_storage else None

        if not self.profile_config:
            log(f"Profile '{self.profile}' not found in the creators table.", verbose=True, is_error=True)
            sys.exit(1)

        self.profile_props = self.profile_config.get('properties', {})
        self.global_props = self.profile_props.get('global', {})
        
        self.verbose = self.args.verbose or self.global_props.get('verbose', False)
        self.browser_profile = self.args.browser_profile or self.global_props.get('browser_profile') or self.profile

        if self.platform:
            self.load_platform_config(self.platform)

    def load_platform_config(self, platform_name):
        """Pick out the platform's properties (scout, reply, video settings) from the profile config."""
        platform_full_props = self.profile_props.get('platform', {}).get(platform_name, {})
        
        self.props = platform_full_props
        
        self.scout_props = platform_full_props.get('scout', {})
        self.reply_props = platform_full_props.get('reply', platform_full_props.get('replies', {}))
        self.video_props = platform_full_props.get('videos', {})
        self.post_props = platform_full_props.get('post', {})
        self.dm_props = platform_full_props.get('dm', {})
        self.follow_props = platform_full_props.get('follow', {})

    def initialize(self, args=None):
        load_dotenv()
        initialize_directories()
        self.parse_args(args)

    def log(self, message, is_error=False, status=None, caller=None):
        log(message, verbose=self.verbose, is_error=is_error, status=status, log_caller_file=caller)

    def run(self):
        raise NotImplementedError("Subclasses must implement run()")

    def execute(self, args=None):
        try:
            self.initialize(args)
            self.run()
        except Exception as e:
            self.log(f"An error occurred: {e}", is_error=True)
