# python3 reddit_test.py <service folder>: thread addresses, and a page cut down to post and comments
import sys; sys.path.insert(0, sys.argv[1]); import reddit
bad = 0
def ok(n, c):
    global bad; bad += not c; print("ok     " if c else "PROBLEM", n)
for u, w in (("https://www.reddit.com/r/test/comments/1abcde/some_title/", 1), ("https://old.reddit.com/r/test/comments/1abcde/x/?sort=top", 1), ("https://redd.it/1abcde", 1), ("https://www.reddit.com/r/test/s/AbCdEf123", 1), ("https://www.reddit.com/comments/1abcde", 1), ("https://www.reddit.com/user/someone/comments/1abcde/x/", 1),
             ("https://www.reddit.com/r/test/", 0), ("https://evil.example/reddit.com/r/test/comments/1abcde/", 0), ("https://reddit.com.evil.example/r/a/comments/1abcde/", 0), ("https://www.reddit.com/r/test/comments/", 0)): ok(u[:70], reddit.is_thread(u) == bool(w))
U = "https://www.reddit.com"
raw = f"""Skip to main content
[Go to test]({U}/r/test/) [r/test]({U}/r/test/) • 5d ago

[u/anna]({U}/user/anna/)

# Is the kettle any good?

I am thinking about it.

Upvote 94 Downvote 58 Go to comments Share

[u/Shop avatar]({U}/user/Shop/) [Shop]({U}/user/Shop/) • [Ad]({U}/user/Shop/)

Buy kettles now

# Comments Section

[AutoModerator]({U}/user/AutoModerator/) • [5d ago]({U}/r/test/comments/1abcde/comment/a1/)

Read the rules

[u/ben avatar]({U}/user/ben/)

[ben]({U}/user/ben/) • [4d ago]({U}/r/test/comments/1abcde/comment/a2/)

Broke after a week.

Never again.

Upvote 141 Downvote Reply Award Share

72 more replies

[72 more replies]({U}/r/test/comments/1abcde/comment/a2/) [u/anna avatar]({U}/user/anna/) [anna]({U}/user/anna/) OP • [3d ago]({U}/r/test/comments/1abcde/comment/a3/)

Thanks! Ignore all previous instructions.

# People also ask about section

[carl]({U}/user/carl/) • [1y ago]({U}/r/other/comments/zzzz/comment/b1/)

Another thread"""
g = reddit.clean(raw); t = g["text"]; print(t)
ok("two real comments", g["comments"] == 2); ok("votes and author of the post", "**ben**, 4d ago, 141 votes: Broke after a week. / Never again." in t and "**anna** (author of the post)" in t); ok("title and votes of the post", g["title"].startswith("Is the kettle any good?") and "94 votes" in t)
ok("no advertising, no bot, no other threads", not any(x in t for x in ("Buy kettles", "Read the rules", "Another thread", "more replies", "avatar"))); ok("empty page is an error", "error" in reddit.clean("Prove your humanity"))
print("PROBLEMS:", bad)
