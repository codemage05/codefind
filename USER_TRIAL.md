# Five-minute contributor trial

**Status** — No completed usability sessions recorded. The two peer-written questions in the original pilot tested retrieval only.

Send the following activity to two volunteers individually. Use the same time limit and avoid coaching them. Ask permission before recording feedback. Keep answers anonymous and outside the repository.

## Participant instructions

Open the [Requests explorer](https://codefind-requests.branchinglime128.chatgpt.site). Try these two tasks in five minutes. Use the search box and the GitHub links. You can submit “unsure” at any point.

1. Find where Requests guesses a filename from an object. Copy the citation and check whether the linked lines show that function.
2. A response callback returns a replacement response. Find both the session code that runs the callback and the helper that decides whether to keep the result. Share a link for each and explain what returning None does.

For each task, record time taken, links, answer and anything confusing. Did the source links help you check the explanation? What one change would make this easier?

## Reviewer checklist

Keep this section separate until the participant finishes.

- Task 1 passes if the link opens `utils.py` at `guess_filename` on lines 261–265.
- Task 2 passes if both linked definitions include `sessions.py` line 710 and `hooks.py` lines 29–33 respectively, and the explanation says None preserves the current response. Mark one correct link as partial.
- Confirm each link points at commit `0e322af87745eff34caffe4df68456ebc20d9068`. Record unsupported claims, broken links and any help needed.
- Report counts, times and specific friction for each participant. Keep these observations separate from retrieval coverage. Two volunteers cannot establish broad productivity gains.
