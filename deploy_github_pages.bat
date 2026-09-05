@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Mahjong DB - GitHub Pages Deploy

echo ========================================
echo Mahjong DB GitHub Pages Deploy
echo ========================================
echo.

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "SITE_DIR=%ROOT_DIR%\site"
set "REPO_URL=%~1"
set "SITE_URL=%~2"
set "PUBLISH_BRANCH=gh-pages"

if "%REPO_URL%"=="" set /p "REPO_URL=GitHub repository URL: "
if "%REPO_URL%"=="" goto :error_repo
if "%SITE_URL%"=="" set /p "SITE_URL=Public site URL: "
if "%SITE_URL%"=="" goto :error_site_url

echo [INFO] Root: %ROOT_DIR%
echo [INFO] Repository: %REPO_URL%
echo [INFO] Site URL: %SITE_URL%
echo.

where git >nul 2>&1
if errorlevel 1 goto :error_git
where python >nul 2>&1
if errorlevel 1 goto :error_python
if not exist "%SITE_DIR%\index.html" goto :error_site

git -C "%ROOT_DIR%" rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
  echo [INFO] Git repository not found. Initializing it now.
  git -C "%ROOT_DIR%" init
  if errorlevel 1 goto :error_git_init
  git -C "%ROOT_DIR%" branch -M main
  if errorlevel 1 goto :error_git_init
)

git -C "%ROOT_DIR%" remote get-url origin >nul 2>&1
if errorlevel 1 (
  git -C "%ROOT_DIR%" remote add origin "%REPO_URL%"
  if errorlevel 1 goto :error_remote
)

echo [1/4] Generating site...
python "%ROOT_DIR%\generate_site.py" --site-url "%SITE_URL%"
if errorlevel 1 goto :error_generate

echo [2/4] Staging files...
git -C "%ROOT_DIR%" add site generate_site.py README.md deploy_github_pages.bat
if errorlevel 1 goto :error_stage

git -C "%ROOT_DIR%" diff --cached --quiet
if errorlevel 1 (
  git -C "%ROOT_DIR%" --no-pager diff --cached --stat
  echo.
  set /p "CONFIRM=Commit and deploy these changes? [y/N]: "
  if /i not "!CONFIRM!"=="y" goto :cancelled
  git -C "%ROOT_DIR%" commit -m "Deploy Mahjong DB static site"
  if errorlevel 1 goto :error_commit
) else echo No new changes to commit.

echo [3/4] Pushing source branch...
git -C "%ROOT_DIR%" fetch origin
if errorlevel 1 goto :error_fetch
git -C "%ROOT_DIR%" show-ref --verify --quiet refs/remotes/origin/main
if not errorlevel 1 (
  git -C "%ROOT_DIR%" merge origin/main --allow-unrelated-histories --no-edit
  if errorlevel 1 goto :error_merge
)
git -C "%ROOT_DIR%" push -u origin HEAD
if errorlevel 1 goto :error_push

echo [4/4] Publishing site to %PUBLISH_BRANCH%...
git -C "%ROOT_DIR%" subtree push --prefix=site origin %PUBLISH_BRANCH%
if errorlevel 1 goto :error_pages

echo.
echo Deployment completed successfully.
echo Public URL: %SITE_URL%
echo Branch: %PUBLISH_BRANCH%
goto :finish

:cancelled
echo Deployment cancelled.
goto :finish
:error_repo
echo [ERROR] GitHub repository URL is required.
goto :finish_error
:error_site_url
echo [ERROR] Public site URL is required.
goto :finish_error
:error_git
echo [ERROR] Git was not found. Install Git and restart Command Prompt.
goto :finish_error
:error_python
echo [ERROR] Python was not found in PATH.
goto :finish_error
:error_site
echo [ERROR] site\index.html was not found: %SITE_DIR%
goto :finish_error
:error_git_init
echo [ERROR] Git initialization failed.
goto :finish_error
:error_remote
echo [ERROR] Could not configure the GitHub remote.
goto :finish_error
:error_generate
echo [ERROR] Site generation failed.
goto :finish_error
:error_stage
echo [ERROR] Git staging failed.
goto :finish_error
:error_commit
echo [ERROR] Git commit failed.
goto :finish_error
:error_push
echo [ERROR] Source branch push failed. Check repository URL and authentication.
goto :finish_error
:error_fetch
echo [ERROR] Could not fetch the remote main branch.
goto :finish_error
:error_merge
echo [ERROR] Could not merge remote main. Resolve conflicts manually, then rerun the batch.
goto :finish_error
:error_pages
echo [ERROR] GitHub Pages branch push failed.
goto :finish_error

:finish_error
echo.
echo Deployment stopped. The message above is the cause.
pause
exit /b 1
:finish
echo.
pause
exit /b 0
