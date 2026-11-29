# Updating the repository and the anonymous mirror

1. Clone your repository (the one behind the anonymous link) and copy the new folder into it:

       git clone <YOUR-REPO-URL> repo && cd repo
       cp -r /path/to/network-emulation .
       git add network-emulation
       git commit -m "Add communication-fault testbed, live-flight check and per-UAV results"
       git push

   (Or, in the GitHub web interface: Add file > Upload files, drag the `network-emulation` folder, commit.)

2. Optional: add one line to the main README, e.g. "Communication-fault experiments (RQ6): see `network-emulation/`."

3. Open https://anonymous.4open.science, sign in, open the anonymized repository and press **Update** (or "Refresh") so the mirror re-reads the repository. Then open the anonymous link in a private window and check that `network-emulation/` is listed.

4. Check the mirror shows no names: the files contain none, but the commit author is hidden only by the mirror, so use the mirror link (not the GitHub link) in the paper.
