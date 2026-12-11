@echo off
rem Copy the latest data from the app, commit and push. GitHub then publishes the site.
cd /d "%~dp0.."
set "PROJECT=%CD%"
cd /d "%~dp0"
docker run --rm -v "%PROJECT%:/w" -w /w/glossary-site python:3.12-slim python -B sync.py || goto :error
git add -A || goto :error
git diff --cached --quiet && echo Nothing new to publish. && goto :end
git commit -m "Update dictionary" || goto :error
git push || goto :error
echo Pushed. GitHub is publishing the site: see the Actions tab of the repository.
goto :end
:error
echo FAILED. See the message above.
:end
pause
