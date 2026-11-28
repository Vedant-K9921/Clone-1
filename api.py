# api.py
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
import auth, database, git_utils, models
from deps import load_repo, pick_branch, REPOS_DIR

router = APIRouter(prefix="/api")
get_db = database.get_db

def iso(dt):                       # your datetimes are naive UTC
    return dt.isoformat() + "Z"

def require_user(request, db):
    user = auth.get_current_user(request, db)
    if not user:
        raise HTTPException(401, "Login required")
    return user

def need_repo(db, username, repo_name, user):
    repo, path = load_repo(db, username, repo_name, user)
    if not repo:
        raise HTTPException(404, "Repository not found")
    return repo, path

class LoginIn(BaseModel):
    username: str
    password: str

@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    u = auth.get_current_user(request, db)
    return {"username": u.username, "email": u.email} if u else None

@router.post("/login")
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == data.username).first()
    if not user or not auth.verify_password(data.password, user.hashed_password):
        raise HTTPException(401, "Invalid username or password")
    response.set_cookie("access_token", auth.create_access_token(user.username),
                        httponly=True, samesite="lax")
    return {"username": user.username, "email": user.email}

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("access_token")
    return {"ok": True}

@router.get("/repos/{username}/{repo_name}")          # metadata for RepoLayout
def repo_meta(username: str, repo_name: str, request: Request, db: Session = Depends(get_db)):
    user = auth.get_current_user(request, db)
    repo, _ = need_repo(db, username, repo_name, user)
    starred = bool(user and db.query(models.Star).filter_by(user_id=user.id, repo_id=repo.id).first())
    return {"name": repo.name, "description": repo.description, "is_private": repo.is_private,
            "owner": username, "is_owner": bool(user and user.id == repo.owner_id),
            "stars": len(repo.stars), "starred": starred}

@router.get("/repos/{username}/{repo_name}/tree")      # replaces browse()
def tree(username: str, repo_name: str, request: Request, branch: str = "main",
         path: str = "", db: Session = Depends(get_db)):
    user = auth.get_current_user(request, db)
    _, rpath = need_repo(db, username, repo_name, user)
    empty = git_utils.is_repo_empty(rpath)
    branch, branches = pick_branch(rpath, branch)
    items = [] if empty else git_utils.get_tree(rpath, branch, path)
    readme_html = None
    if not path:
        for item in items:
            if item["name"].lower() == "readme.md":
                text = git_utils.get_file_content(rpath, branch, item["path"])
                if text:
                    import markdown
                    readme_html = markdown.markdown(text, extensions=["fenced_code"])
    return {"empty": empty, "branch": branch, "branches": branches,
            "items": items, "readme_html": readme_html}