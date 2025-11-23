"""
generate_demo_data.py

Description:
    Utility script to populate the database with sample data for project demo.
    NOTE: This script clears the existing data in your database.

Usage:
    python manage.py shell < generate_demo_data.py
"""

import os
import random
from datetime import timedelta

import django
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from peachpuff.models import Author, Follow, Entry, Comment, Like

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "socialdistribution.settings")
django.setup()

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000")

# Nole: The following mock authors/entries/comments were written with completion assistance from OpenAi, ChatGPT, 2025-11-23

AUTHORS = {
    "Murphy Cooper": "https://static.wikia.nocookie.net/interstellarfilm/images/5/5c/Tumblr_nctnc1L9KP1tcke65o1_500.png/revision/latest?cb=20141004221346",
    "Vincent Vega": "https://static.wikia.nocookie.net/quentin-tarantino/images/3/30/Hgtyf1.jpg/revision/latest?cb=20180120180145",
    "Jules Winnfield": "https://static.wikia.nocookie.net/pulpfiction/images/b/b6/Jules.jpg/revision/latest?cb=20090501131406",
    "Mia Wallace": "https://upload.wikimedia.org/wikipedia/en/thumb/4/42/Mia_Wallace.jpeg/250px-Mia_Wallace.jpeg",
    "Rick Dalton": "https://static.wikia.nocookie.net/moviedatabase/images/1/14/Rick_Dalton.jpg/revision/latest?cb=20200115165320",
    "Cliff Booth": "https://variety.com/wp-content/uploads/2023/03/MCDONUP_EC187.jpg",
    "Tyler Durden": "https://bamfstyle.com/wp-content/uploads/2016/05/fctyler-main.jpg",
    "Marla Singer": "https://static.wikia.nocookie.net/fightclub/images/c/cf/Marla_01.jpg/revision/latest/scale-to-width-down/340?cb=20110930070649",
    "Bob Ferguson": "https://carboncostume.com/wordpress/wp-content/uploads/2025/10/Bob-Ferguson-from-One-Battle-After-Another.jpg",
    "Dani Ardor": "https://tilt.goombastomp.com/wp-content/uploads/2020/10/HappyFlower.jpg",
    "Chris Washington": "https://static.wikia.nocookie.net/p__/images/e/eb/Screen-Shot-Get-Out_1.png/revision/latest?cb=20171031191257&path-prefix=protagonist",
    "Teddy Daniels": "https://www.themarysue.com/wp-content/uploads/2023/07/leo-dicaprio-in-shutter-island-2.jpeg?fit=1200%2C675",
}

ENTRIES = [
    {
        "title": "Campus coffee recs",
        "description": "Need better coffee lately.",
        "content": "Does anyone have good coffee spot recommendations on campus?",
    },
    {
        "title": "ISO Spotify playlists",
        "description": "Need something new for studying.",
        "content": "Drop your best study playlists. I’m trying to lock in.",
    },
    {
        "title": "Campus tunnels?",
        "description": "Random question about north campus.",
        "content": "Has anyone heard of the underground tunnels under north campus or is that just a myth?",
    },
    {
        "title": "Basketball runs?",
        "description": "Looking for casual games.",
        "content": "Do people run pickup basketball anywhere on campus?",
    },
    {
        "title": "Shirtless guy rollerblading?",
        "description": "I can't be the only one",
        "content": "Anybody else see a shirtless guy rollerblading in Quad while playing guitar?",
    },
    {
        "title": "LRT escalator",
        "description": "They can't keep getting away with this",
        "content": "Why is the LRT escalator at University station always broken or under maintenance?",
    },
    {
        "title": "Golden Bears game tonight",
        "description": "Bears vs Dinos",
        "content": "Who’s heading to the Golden Bears hockey game tonight?",
    },
    {
        "title": "Pandas game",
        "description": "Volleyball",
        "content": "Watched the Pandas play tonight and had a really good time. Can't wait for next weekend!",
    },
    {
        "title": "BearTracks",
        "description": "Enrollment season is chaos.",
        "content": "How does BearTracks still crash every single year when everyone tries to enroll?",
    },
    {
        "title": "Important proposal",
        "description": "URGENT",
        "content": "Petition to get a GUBA statue in the middle of main quad. Someone help me reach Flanagan.",
    },
    {
        "title": "Option recommendations",
        "description": "Which courses stood out?",
        "content": "Which courses at UofA turned out better than expected? Looking for recs.",
    },
    {
        "title": "Locked in",
        "description": "Actually productive today",
        "content": "Got way more done on campus today than I expected.",
    },
]

COMMENT_MAP = {
    "Campus coffee recs": [
        "Remedy is goated",
        "I go to Tims!",
        "Daily Grind clears everything else",
    ],
    "ISO Spotify playlists": [
        "Lo-fi", 
        "Film scores help me focus", 
        "I listen to DJ sets"
    ],
    "Campus tunnels?": [
        "They're real", 
        "My prof mentioned them once", 
        "I want to know more!"
    ],
    "Basketball runs?": [
        "Van Vliet runs are fun",
        "People play at the courts beside Clare Drake",
        "I also am interested!",
    ],
    "Shirtless guy rollerblading?": [
        "Campus legend",
        "I saw him too!",
        "Can't believe I missed this",
    ],
    "LRT escalator": [
        "Always broken smh",
        "Never works when you need it",
        "This thing hates students",
    ],
    "Golden Bears game tonight": [
        "I am", 
        "Can't wait", 
        "Me!"
    ],
    "Pandas game": [
        "Pandas games are elite", 
        "Was a fun game!", 
        "Need to go next time"
    ],
    "BearTracks": [
        "Crashes every year", 
        "It'll never change", 
        "Worst part of enrolment"
    ],
    "Important proposal": [
        "I'd sign that", 
        "We need this", 
        "I want Patches!"
    ],
    "Option recommendations": [
        "SOC 100 was way better than I expected",
        "PSYCO 104",
        "FS courses are fun",
    ],
    "Locked in": [
        "Huge", 
        "Same", 
        "Academic weapon"
    ],
}


# Clear old database
Like.objects.all().delete()
Comment.objects.all().delete()
Follow.objects.all().delete()
Entry.objects.all().delete()
Author.objects.all().delete()
User.objects.all().delete()


# Login info for other nodes
remote_login_details = settings.REMOTE_USER
user = User.objects.create_user(
        username=remote_login_details['username'],
        password=remote_login_details['password'],
    )
print(f"""Created remote login: 
    username: {remote_login_details['username']}
    password: {remote_login_details['password']}""")


# Create admin user
authors = []
demo_user = User.objects.create_user(username="demo", password="demo_password")

demo_author = Author(
    user=demo_user,
    display_name="Demo Admin",
    github_url="https://github.com/demo",
    profile_image="https://nofilmschool.com/media-library/the-social-network.png?id=34060811&width=2000&height=1500&coordinates=775%2C0%2C79%2C0",
    is_admin=True,
    is_verified=True,
    host=f"{BASE_URL}/api/",
    web=f"{BASE_URL}/authors/demo_admin",
)
demo_author.save(base_url=BASE_URL)
authors.append(demo_author)

print("Created demo admin author profile")


# Create demo authors
for name, image_url in AUTHORS.items():
    username = name.replace(" ", "").lower()

    user = User.objects.create_user(username=username, password="password")

    author = Author(
        user=user,
        display_name=name,
        github_url=f"https://github.com/{username}",
        profile_image=image_url,
        is_admin=False,
        is_verified=True,
        host=f"{BASE_URL}/api/",
        web=f"{BASE_URL}/authors/{username}",
    )
    author.save(base_url=BASE_URL)
    authors.append(author)

    print(f"Created author: {name}")


# Create follow relationships
follows_created = 0
for author in authors:
    num_to_follow = random.randint(1, 5)
    possible_followings = [a for a in authors if a != author]
    following_authors = random.sample(
        possible_followings, min(num_to_follow, len(possible_followings))
    )
    for followed_author in following_authors:
        Follow.objects.create(follower=author, following=followed_author, status="ACCEPTED")
        follows_created += 1

print(f"Created {follows_created} follow relationships")


# Create entries
entries = []
for post in ENTRIES:
    author = random.choice(authors)
    hours_ago = random.randint(1, 72)

    entry = Entry(
        author=author,
        title=post["title"],
        description=post["description"],
        content=post["content"],
        content_type="text/plain",
        visibility="PUBLIC",
        deleted=False,
        published=timezone.now() - timedelta(hours=hours_ago),
    )
    entry.save(base_url=BASE_URL)
    entries.append(entry)
    print(f"Created post: {post['title']} by {author.display_name}")


# Create comments
comments = []
for entry in entries:
    possible_comments = COMMENT_MAP[entry.title]
    num_comments = random.randint(1, min(3, len(possible_comments)))

    for _ in range(num_comments):
        commenter = random.choice([a for a in authors if a != entry.author])
        minutes_after = random.randint(5, 120)

        comment = Comment(
            author=commenter,
            entry=entry,
            content=random.choice(possible_comments),
            content_type="text/plain",
            published=entry.published + timedelta(minutes=minutes_after),
        )
        comment.save(base_url=BASE_URL)
        comments.append(comment)

        print(f"Comment added to: {entry.title}")


# Creating likes on entries
for entry in entries:
    num_likes = random.randint(1, 7)
    likers = random.sample([a for a in authors if a != entry.author], min(num_likes, len(authors) - 1))

    for liker in likers:
        like = Like(
            author=liker,
            object_type=ContentType.objects.get_for_model(Entry),
            object=entry.fqid,
            published=entry.published + timedelta(minutes=random.randint(1, 180)),
        )
        like.save(base_url=BASE_URL)

    print(f"Created {len(likers)} likes on entry {entry.title}")


# Create likes on comments
for comment in comments:
    num_likes = random.randint(1, 3)
    likers = random.sample([a for a in authors if a != comment.author], min(num_likes, len(authors) - 1))

    for liker in likers:
        like = Like(
            author=liker,
            object_type=ContentType.objects.get_for_model(Comment),
            object=comment.fqid,
            published=comment.published + timedelta(minutes=random.randint(1, 120)),
        )
        like.save(base_url=BASE_URL)

    print(f"Created {len(likers)} likes on comment {comment.id}")

# Print results
print("Demo data generation complete!")
print(f"Created {Author.objects.count()} authors")
print(f"Created {follows_created} follow relationships")
print(f"Created {Entry.objects.count()} entries")
print(f"Created {Comment.objects.count()} comments")
print(f"Created {Like.objects.count()} likes")
