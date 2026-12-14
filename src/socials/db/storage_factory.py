"""One place to get a storage object by name: get_storage('instagram', profile, 'learning') and so on."""
from typing import Dict, Optional, Type

from socials.db.base_storage import BaseStorage
from socials.db.creator_analyses import InstagramCreatorAnalysesStorage
from socials.db.creator_posts import InstagramCreatorPostsStorage
from socials.db.learning import InstagramLearningStorage
from socials.db.niche_brain import InstagramNicheBrainStorage
from socials.db.posts import InstagramPostsStorage
from socials.db.scouter import InstagramScouterStorage
from socials.db.targets import InstagramTargetsStorage
from socials.utils.logger_util import _log as log

# feature name -> the storage class for that table
INSTAGRAM_STORAGES: Dict[str, Type[BaseStorage]] = {
    'learning': InstagramLearningStorage,
    'posts': InstagramPostsStorage,
    'targets': InstagramTargetsStorage,
    'scouter': InstagramScouterStorage,
    'creator_posts': InstagramCreatorPostsStorage,
    'creator_analyses': InstagramCreatorAnalysesStorage,
    'niche_brain': InstagramNicheBrainStorage,
}


def get_storage(platform: str, profile_name: str, feature: str = 'action', verbose: bool = False) -> Optional[BaseStorage]:
    """Return the storage object for a feature (see INSTAGRAM_STORAGES), or None, with a logged error, for an
    unknown platform or feature."""
    platform = platform.lower().strip()
    feature = feature.lower().strip()
    if platform != 'instagram':
        log(f"Unsupported platform: {platform}. This repo supports: instagram", verbose, is_error=True, log_caller_file="storage_factory.py")
        return None
    storage_class = INSTAGRAM_STORAGES.get(feature)
    if storage_class is None:
        log(f"Unsupported Instagram feature: {feature}. Supported: {', '.join(INSTAGRAM_STORAGES)}", verbose, is_error=True, log_caller_file="storage_factory.py")
        return None
    log(f"Creating Instagram {feature} storage for profile: {profile_name}", verbose, log_caller_file="storage_factory.py")
    return storage_class(profile_name)
