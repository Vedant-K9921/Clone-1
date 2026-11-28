# deps.py
import os

import git_utils
import models

REPOS_DIR = "./repos"


def load_repo(db, username, repo_name, user):
    """Return (repo, path) or (None, None). Private repos are hidden from other people."""
    owner = db.query(models.User).filter(models.User.username == username).first()
    if not owner or not git_utils.valid_name(repo_name):
        return None, None
    repo = db.query(models.Repository).filter_by(owner_id=owner.id, name=repo_name).first()
    if not repo:
        return None, None
    if repo.is_private and (not user or user.id != owner.id):
        return None, None
    return repo, git_utils.repo_path(REPOS_DIR, username, repo_name)


def pick_branch(path, branch):
    """Use the requested branch if it exists, otherwise main, otherwise the first one."""
    branches = git_utils.get_branches(path)
    if branch in branches:
        return branch, branches
    if "main" in branches:
        return "main", branches
    return (branches[0] if branches else "main"), branches