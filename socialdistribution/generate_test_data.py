import os
import django
from datetime import datetime, timedelta
import random
from peachpuff.models import Author, Follow, Entry, Comment, Like
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType


# to run this file and generate test data run python manage.py shell < generate_test_data.py
# and also dont worry about the dateTime warnings for now

#It will clear your db so be careful
#    |
#    |
#    v

Like.objects.all().delete()
Comment.objects.all().delete()
Entry.objects.all().delete()
Author.objects.all().delete()
Author.objects.exclude(id='nole').delete() # Temporary: keep your profile until authentication implementation
User.objects.all().delete()

authors = []
for i in range(1, 11):
    user = User.objects.create_user(
            username=f'user{i}',
            password=f'password{i}',
        )
    author = Author.objects.create(
        id=f'user{i}',
        fqid=f'http://localhost:8000/api/authors/user{i}',
        user=user,
        display_name=f'User {i}',
        github_url=f'https://github.com/user{i}',
        password=f'password{i}',
        profile_image=f'https://i.pravatar.cc/150?img={i}',
        is_admin=(i == 1)
    )
    authors.append(author)
    print(f"Created {author.id}")

# Create random following relationships among the generated authors
Follow.objects.all().delete()
follows_created = 0
for author in authors:
    num_to_follow = random.randint(1, 5)
    possible_followings = [a for a in authors if a != author]
    following_authors = random.sample(possible_followings, min(num_to_follow, len(possible_followings)))
    for followed_author in following_authors:
        Follow.objects.create(follower=author, following=followed_author)
        follows_created += 1


entries = []
for i in range(1, 21):
    author_index = (i % 10) + 1
    author = authors[author_index - 1]
    hours_ago = i * 2
    
    content_lines = '\n'.join([f'This is sentence {j} of post {i}.' for j in range(1, author_index + 1)])
    
    entry = Entry.objects.create(
        author=author,
        fqid=f'http://localhost:8000/api/authors/{author.id}/entries/{i}',
        title=f'Post {i}',
        description=f'Description for post {i}',
        content=content_lines,
        content_type='text/plain',
        visibility='PUBLIC',
        deleted=False,
        published=datetime.now() - timedelta(hours=hours_ago)
    )
    entries.append(entry)
    print(f"Created {entry.title} by {author.display_name}")

comment_serial = 0
comments = []
for entry in entries[:10]:
    num_comments = random.randint(2, 5)
    for j in range(num_comments):
        commenter = random.choice(authors)
        minutes_after = random.randint(10, 180)
        comment = Comment.objects.create(
            author=commenter,
            fqid=f'http://localhost:8000/api/authors/{commenter.id}/commented/{comment_serial}',
            entry=entry,
            content=f'Comment {j+1} on {entry.title}',
            content_type='text/plain',
            published=entry.published - timedelta(minutes=minutes_after)
        )
        comment_serial += 1
        comments.append(comment)
        print(f"Created comment by {commenter.display_name}")

like_serial = 0
for entry in entries:
    num_likes = random.randint(5, 15)
    likers = random.sample(authors, min(num_likes, len(authors)))
    
    for liker in likers:
        Like.objects.create(
            author=liker,
            fqid=f'http://localhost:8000/api/authors/{liker.id}/liked/{like_serial}',
            object_type=ContentType.objects.get_for_model(Entry),
            object=entry.fqid,
            published=entry.published - timedelta(minutes=random.randint(5, 300))
        )
        like_serial += 1
    print(entry.likes.count())
    print(f"Created {len(likers)} likes for {entry.title}")

for comment in comments:
    num_likes = random.randint(5, 15)
    likers = random.sample(authors, min(num_likes, len(authors)))
    
    for liker in likers:
        Like.objects.create(
            author=liker,
            fqid=f'http://localhost:8000/api/authors/{liker.id}/liked/{like_serial}',
            object_type=ContentType.objects.get_for_model(Comment),
            object=comment.fqid,
            published=comment.published - timedelta(minutes=random.randint(5, 300))
        )
        like_serial += 1
    print(f"Created {len(likers)} comments likes for comment {comment.id}")

print("\nTest data generation complete!")
print(f"Created {Author.objects.count()} authors")
print(f"Created {follows_created} follow relationships")
print(f"Created {Entry.objects.count()} entries")
print(f"Created {Comment.objects.count()} comments")
print(f"Created {Like.objects.count()} likes")
