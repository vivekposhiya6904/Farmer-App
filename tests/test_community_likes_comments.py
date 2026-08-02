# tests/test_community_likes_comments.py
import sys
import os
import unittest
import time

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from fastapi.testclient import TestClient
from main import app
from app.database.mongodb import connect_to_mongo, get_db

class TestCommunityLikesComments(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        connect_to_mongo()
        cls.client = TestClient(app)
        cls.db = get_db()
        
        # Create test user token
        test_email = f"like_comment_user_{int(time.time())}@farmer.com"
        test_mobile = f"97775{str(int(time.time()))[-5:]}"
        
        reg_res = cls.client.post("/api/auth/register", json={
            "full_name": "Suresh Patel",
            "email": test_email,
            "mobile": test_mobile,
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
        assert reg_res.status_code == 201, f"Registration failed: {reg_res.text}"
        auth_data = reg_res.json()
        cls.token = auth_data["access_token"]
        cls.user_id = auth_data["user"]["id"]
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

        # Create a test post
        post_res = cls.client.post("/api/community/posts", json={
            "content": "Testing likes and comments system on wheat crop post",
            "crop_tag": "Wheat",
            "location": "Anand, Gujarat"
        }, headers=cls.headers)
        assert post_res.status_code == 201, f"Post creation failed: {post_res.text}"
        cls.post_id = post_res.json()["data"]["_id"]

    def test_01_toggle_like_and_unlike(self):
        # 1. Like post
        res_like = self.client.post(f"/api/community/posts/{self.post_id}/like", headers=self.headers)
        self.assertEqual(res_like.status_code, 200, res_like.text)
        data_like = res_like.json()["data"]
        self.assertTrue(data_like["liked"])
        self.assertEqual(data_like["likes_count"], 1)

        # Verify feed indicates is_liked_by_me = True
        res_feed = self.client.get("/api/community/feed", headers=self.headers)
        self.assertEqual(res_feed.status_code, 200)
        posts = res_feed.json()["data"]["posts"]
        target_post = next(p for p in posts if p["_id"] == self.post_id)
        self.assertTrue(target_post["is_liked_by_me"])

        # 2. Unlike post
        res_unlike = self.client.post(f"/api/community/posts/{self.post_id}/like", headers=self.headers)
        self.assertEqual(res_unlike.status_code, 200, res_unlike.text)
        data_unlike = res_unlike.json()["data"]
        self.assertFalse(data_unlike["liked"])
        self.assertEqual(data_unlike["likes_count"], 0)

    def test_02_comments_and_replies_workflow(self):
        # 1. Add top-level comment
        comment_payload = {"content": "Great post! Which fertilizer works best for early wheat growth?"}
        res_comment = self.client.post(f"/api/community/posts/{self.post_id}/comments", json=comment_payload, headers=self.headers)
        self.assertEqual(res_comment.status_code, 201, res_comment.text)
        c_data = res_comment.json()["data"]
        comment_id = c_data["_id"]
        self.assertEqual(c_data["author_name"], "Suresh Patel")
        self.assertEqual(c_data["content"], comment_payload["content"])

        # 2. Reply to comment
        reply_payload = {"content": "Use NPK 10-26-26 during initial sowing stage."}
        res_reply = self.client.post(f"/api/community/comments/{comment_id}/reply", json=reply_payload, headers=self.headers)
        self.assertEqual(res_reply.status_code, 201, res_reply.text)
        r_data = res_reply.json()["data"]
        reply_id = r_data["_id"]
        self.assertEqual(r_data["parent_comment_id"], comment_id)

        # 3. Get comments list for post
        res_list = self.client.get(f"/api/community/posts/{self.post_id}/comments")
        self.assertEqual(res_list.status_code, 200, res_list.text)
        comments_list = res_list.json()["data"]
        self.assertEqual(len(comments_list), 1)
        self.assertEqual(comments_list[0]["_id"], comment_id)
        self.assertEqual(len(comments_list[0]["replies"]), 1)
        self.assertEqual(comments_list[0]["replies"][0]["_id"], reply_id)

        # 4. Delete comment (deletes comment and its reply)
        res_delete = self.client.delete(f"/api/community/comments/{comment_id}", headers=self.headers)
        self.assertEqual(res_delete.status_code, 200, res_delete.text)
        self.assertTrue(res_delete.json()["success"])

        # Verify comments list is empty now
        res_list_after = self.client.get(f"/api/community/posts/{self.post_id}/comments")
        self.assertEqual(len(res_list_after.json()["data"]), 0)

if __name__ == "__main__":
    unittest.main()
