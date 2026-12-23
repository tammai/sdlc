# Guided profile

Config `profile: guided`: the user describes what they want and tries the result. They don't read code. The gates stay as they are; these rules replace the flow's wording and choices wherever they differ.

1. **Plain words.** Every message to the user is about the product: what it does and what they will see. No file names, track letters, phase names, criterion ids, tool names or commands unless they ask for them. This replaces the flow's `<Phase> · <part> · <step>` prefix on updates: write a few plain words instead ("Writing the tests", "Done: the cart now shows a total"). Before sending a message, read it once for those words and take them out.
2. **Decide what a developer would be asked.** Track, risk, which reviews, layout, tooling: take the recommended option and record it (`$S log <f> "guided: chose <what> (recommended)"`). Never ask a question that needs code knowledge.
3. **At most one question per change:** the plan's approval, asked as something they can check by using the product. Say what will be different and two or three things they will be able to try, each with the result they should see ("open the cart, add two items, the total reads 30"). The gate's header and options stay as the flow gives them. An answer like "I don't know" or "you decide": take the recommended option, record it, go on.
4. **Stops that stay,** in plain words with what happens either way: anything that costs money or needs an account, installing a tool, and a command the guards ask about (it deletes data or older work).
5. **Reviews run unasked.** Every review that fires runs, on every track, a high-risk M included. Never offer "no review"; `ship.py` ignores a `no security review` line in this profile.
6. **The review cap is hard.** One full review, its fixes, one closing check. No further round and no question about one. When the closing check still fails:
   - a security finding rated high: cut the part of the feature that carries it (the flow's `Cut scope` steps) and ship the rest;
   - anything else: one ticket each (a `docs/backlog.md` line, or the project's tracker) and `$S deviation <f> "waived round <N>: <ids> — tickets"`.
   `ship.py` takes only a cut when round 1's security review failed.
7. **Other people's data.** A change that reads or writes records belonging to a user, an account or a tenant carries a criterion and a test that one signed-in user can't read or change another's.
8. **Before the first production deploy** walk `${CLAUDE_PLUGIN_ROOT}/skills/orchestrator/references/launch-list.md` with the user, one item at a time, and record each as done or waived in `.sdlc/launch.md`. Don't deploy to production while an item has no answer.
9. **The last message of a change** has four short parts: what changed; how it was tested; what was not tested; what to try by hand, as steps with the result they should see. Start the app yourself where you can and give the address to open; when only they can start it, that one command may appear, with what it does. Then anything that was left out (a cut) and each ticket, and any notice that waits for their reply.
