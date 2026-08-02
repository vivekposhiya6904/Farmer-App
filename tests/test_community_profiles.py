# tests/test_community_profiles.py
import sys
import os
import unittest
import time

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from fastapi.testclient import TestClient
from main import app
from app.database.mongodb import connect_to_mongo, get_db

class TestCommunityProfiles(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        connect_to_mongo()
        cls.client = TestClient(app)
        cls.db = get_db()
        
        # Create test user 1 (Authenticated Farmer)
        u1_email = f"profile_user_{int(time.time())}@farmer.com"
        u1_mobile = f"96665{str(int(time.time()))[-5:]}"
        
        reg1 = cls.client.post("/api/auth/register", json={
            "full_name": "Vikram Singh",
            "email": u1_email,
            "mobile": u1_mobile,
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
        assert reg1.status_code == 201, f"User 1 reg failed: {reg1.text}"
        auth1 = reg1.json()
        cls.token1 = auth1["access_token"]
        cls.user_id1 = auth1["user"]["id"]
        cls.headers1 = {"Authorization": f"Bearer {cls.token1}"}

        # Create a test post for User 1
        post_res = cls.client.post("/api/community/posts", json={
            "content": "Sugarcane farming advice needed for Mandya region",
            "crop_tag": "Sugarcane",
            "location": "Mandya, Karnataka"
        }, headers=cls.headers1)
        assert post_res.status_code == 201, f"Post creation failed: {post_res.text}"
        cls.post_id = post_res.json()["data"]["_id"]

    def test_01_get_and_update_profile(self):
        # 1. Get own profile
        res_me = self.client.get("/api/community/profile/me", headers=self.headers1)
        self.assertEqual(res_me.status_code, 200, res_me.text)
        p_data = res_me.json()["data"]
        self.assertEqual(p_data["full_name"], "Vikram Singh")
        self.assertIn("stats", p_data)
        self.assertEqual(p_data["stats"]["total_posts"], 1)

        # 2. Update profile (bio & village)
        update_payload = {
            "bio": "Expert in sugarcane & paddy organic farming.",
            "village": "Mandya Village",
            "district": "Mandya",
            "state": "Karnataka"
        }
        res_put = self.client.put("/api/community/profile", json=update_payload, headers=self.headers1)
        self.assertEqual(res_put.status_code, 200, res_put.text)
        updated_p = res_put.json()["data"]
        self.assertEqual(updated_p["bio"], update_payload["bio"])
        self.assertEqual(updated_p["village"], update_payload["village"])

    def test_02_user_posts_and_soft_delete(self):
        # 1. Fetch own posts
        res_posts = self.client.get("/api/community/profile/me/posts", headers=self.headers1)
        self.assertEqual(res_posts.status_code, 200, res_posts.text)
        user_posts = res_posts.json()["data"]["posts"]
        self.assertEqual(len(user_posts), 1)
        self.assertEqual(user_posts[0]["_id"], self.post_id)

        # 2. Soft delete post
        res_del = self.client.delete(f"/api/community/posts/{self.post_id}", headers=self.headers1)
        self.assertEqual(res_del.status_code, 200, res_del.text)

        # 3. Verify post is hidden from own posts and feed
        res_posts_after = self.client.get("/api/community/profile/me/posts", headers=self.headers1)
        self.assertEqual(len(res_posts_after.json()["data"]["posts"]), 0)

        res_feed = self.client.get("/api/community/feed")
        feed_posts = res_feed.json()["data"]["posts"]
        self.assertFalse(any(p["_id"] == self.post_id for p in feed_posts))

if __name__ == "__main__":
    unittest.main()
