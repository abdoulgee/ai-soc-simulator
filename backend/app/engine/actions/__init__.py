"""Reviewed handlers for the registered actions."""

from app.core.config import Settings
from app.engine.action_catalog import ActionCatalogue
from app.engine.actions.ssh_login import ssh_login_action
from app.engine.actions.training_files import TrainingFiles


def create_catalogue(settings: Settings) -> ActionCatalogue:
    files = TrainingFiles(settings.training_dir)
    return ActionCatalogue([ssh_login_action(), *files.actions()])
