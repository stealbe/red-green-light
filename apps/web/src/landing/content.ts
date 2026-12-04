export const REPO_URL = "https://github.com/stealbe/red-green-light"

/** Shown as a copy-paste hint on the page; the localhost address is text, not a request. */
export const LOCAL_RUN = `git clone ${REPO_URL}.git
cd red-green-light
git switch dev
.\\scripts\\setup.ps1
.\\scripts\\dev.ps1     # http://localhost:5173`
