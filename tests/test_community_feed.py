# tests/test_community_feed.py
import sys
import os
import unittest
import time

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from fastapi.testclient import TestClient
from main import app
from app.database.mongodb import connect_to_mongo, get_db

class TestCommunityFeed(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        connect_to_mongo()
        cls.client = TestClient(app)
        cls.db = get_db()
        
        # Create test user token
        test_email = f"community_test_{int(time.time())}@farmer.com"
        test_mobile = f"98765{str(int(time.time()))[-5:]}"
        
        reg_res = cls.client.post("/api/auth/register", json={
            "full_name": "Ramesh Patel",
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
        
    def test_01_create_post(self):
        payload = {
            "content": "Our cotton crop harvest looks great this season! Any tips for pest prevention?",
            "crop_tag": "Cotton",
            "location": "Rajkot, Gujarat",
            "image_url": "https://example.com/cotton_leaf.jpg"
        }
        res = self.client.post("/api/community/posts", json=payload, headers=self.headers)
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["author_name"], "Ramesh Patel")
        self.assertEqual(data["data"]["crop_tag"], "Cotton")
        self.assertEqual(data["data"]["content"], payload["content"])
        
    def test_02_get_feed_pagination(self):
        # Create 2 more posts
        p2 = {"content": "Wheat sowing started in Junagadh", "crop_tag": "Wheat", "location": "Junagadh"}
        p3 = {"content": "Groundnut price rising in APMC market", "crop_tag": "Groundnut", "location": "Amreli"}
        
        self.client.post("/api/community/posts", json=p2, headers=self.headers)
        self.client.post("/api/community/posts", json=p3, headers=self.headers)
        
        # Test Feed page 1 limit 2
        res = self.client.get("/api/community/feed", params={"page": 1, "limit": 2})
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertGreaterEqual(len(data["posts"]), 2)
        self.assertTrue(data["has_more"])
        
        # Test Crop Tag filter
        res_cotton = self.client.get("/api/community/feed", params={"crop_tag": "Cotton"})
        self.assertEqual(res_cotton.status_code, 200)
        cotton_posts = res_cotton.json()["data"]["posts"]
        self.assertTrue(all(p["crop_tag"].lower() == "cotton" for p in cotton_posts))

    def test_03_upload_image(self):
        # Create a dummy image file
        files = {"file": ("test_photo.jpg", b"dummy image bytes content", "image/jpeg")}
        res = self.client.post("/api/community/image/upload", files=files, headers=self.headers)
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("/uploads/images/img_", data["data"]["image_url"])

if __name__ == "__main__":
    unittest.main()
