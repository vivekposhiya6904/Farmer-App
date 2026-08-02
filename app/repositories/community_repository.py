# app/repositories/community_repository.py
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from bson import ObjectId

from app.database.mongodb import get_db
from app.models.user_model import UserModel
from app.models.community_video import CommunityVideoModel
from app.models.community_post import CommunityPostModel

logger = logging.getLogger(__name__)

class CommunityRepository:
    """Repository for community videos, posts, likes, comments & profiles - LAZY LOADING"""

    def __init__(self):
        self.db = None
        self.user_model = None
        self.video_model = None
        self.post_model = None
        self.comments_collection = None
        self.notifications_collection = None
        self.reports_collection = None
        self.blocks_collection = None

    def _ensure_connection(self):
        """Ensure database connection is established (lazy loading)"""
        try:
            if self.db is None:
                self.db = get_db()
                self.user_model = UserModel(self.db)
                self.video_model = CommunityVideoModel(self.db)
                self.post_model = CommunityPostModel(self.db)
                self.comments_collection = self.db["community_comments"]
                self.notifications_collection = self.db["community_notifications"]
                self.reports_collection = self.db["community_reports"]
                self.blocks_collection = self.db["user_blocks"]
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB in CommunityRepository: {e}")
            raise

    def save_video_metadata(self, video_data: Dict[str, Any]) -> str:
        """Save video upload metadata"""
        self._ensure_connection()
        try:
            return self.video_model.save_video_metadata(video_data)
        except Exception as e:
            logger.error(f"Error saving video metadata: {e}")
            raise

    def get_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get video metadata by ID"""
        self._ensure_connection()
        try:
            return self.video_model.get_video_by_id(video_id)
        except Exception as e:
            logger.error(f"Error getting video metadata for {video_id}: {e}")
            return None

    def create_post(self, post_data: Dict[str, Any]) -> str:
        """Create a community feed post"""
        self._ensure_connection()
        try:
            return self.post_model.create_post(post_data)
        except Exception as e:
            logger.error(f"Error creating community post: {e}")
            raise

    def get_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """Get post document by ID"""
        self._ensure_connection()
        try:
            return self.post_model.get_post_by_id(post_id)
        except Exception as e:
            logger.error(f"Error getting post {post_id}: {e}")
            return None

    def get_feed(self, page: int = 1, limit: int = 10, crop_tag: Optional[str] = None, current_user_id: Optional[str] = None) -> Dict[str, Any]:
        """Get paginated community feed posts (filtering out soft deleted, hidden, and blocked user posts)"""
        self._ensure_connection()
        try:
            query: Dict[str, Any] = {
                "is_deleted": {"$ne": True},
                "is_hidden": {"$ne": True},
                "moderation_status": {"$nin": ["hidden", "removed"]}
            }

            if current_user_id:
                blocked_ids = list(self.get_blocked_user_ids(current_user_id))
                if blocked_ids:
                    query["author_id"] = {"$nin": blocked_ids}

            if crop_tag and crop_tag.strip().lower() != "all":
                query["crop_tag"] = {"$regex": f"^{crop_tag.strip()}$", "$options": "i"}

            total_count = self.post_model.collection.count_documents(query)
            skip = (page - 1) * limit

            cursor = self.post_model.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)

            posts = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                likes_list = doc.get("likes", [])
                doc["is_liked_by_me"] = (current_user_id in likes_list) if current_user_id else False

                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                if isinstance(doc.get("updated_at"), datetime):
                    doc["updated_at"] = doc["updated_at"].isoformat()
                posts.append(doc)

            has_more = (skip + len(posts)) < total_count

            return {
                "posts": posts,
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "has_more": has_more
            }
        except Exception as e:
            logger.error(f"Error fetching community feed: {e}")
            raise

    def toggle_like(self, post_id: str, user_id: str) -> Dict[str, Any]:
        """Toggle like/unlike for a post by user_id"""
        self._ensure_connection()
        try:
            post = self.post_model.get_post_by_id(post_id)
            if not post or post.get("is_deleted"):
                raise ValueError("Post not found")

            likes = post.get("likes", [])
            obj_id = ObjectId(post_id)

            if user_id in likes:
                self.post_model.collection.update_one(
                    {"_id": obj_id},
                    {"$pull": {"likes": user_id}, "$inc": {"likes_count": -1}}
                )
                updated_post = self.post_model.get_post_by_id(post_id)
                new_count = max(0, updated_post.get("likes_count", 0))
                return {"liked": False, "likes_count": new_count}
            else:
                self.post_model.collection.update_one(
                    {"_id": obj_id},
                    {"$addToSet": {"likes": user_id}, "$inc": {"likes_count": 1}}
                )
                updated_post = self.post_model.get_post_by_id(post_id)
                new_count = updated_post.get("likes_count", 0)

                # Trigger Notification for post author
                recipient_id = post.get("author_id")
                actor_user = self.user_model.get_user_profile(user_id) or {}
                actor_name = actor_user.get("full_name") or "A farmer"
                actor_avatar = actor_user.get("profile_image")
                self.create_notification(
                    recipient_user_id=recipient_id,
                    actor_user_id=user_id,
                    actor_name=actor_name,
                    actor_avatar=actor_avatar,
                    notification_type="like",
                    post_id=post_id,
                    message=f"{actor_name} liked your post."
                )

                return {"liked": True, "likes_count": new_count}
        except Exception as e:
            logger.error(f"Error toggling like for post {post_id}: {e}")
            raise

    def create_comment(self, post_id: str, author_id: str, author_name: str, content: str, author_avatar: Optional[str] = None) -> Dict[str, Any]:
        """Add a top-level comment to a post"""
        self._ensure_connection()
        try:
            post = self.post_model.get_post_by_id(post_id)
            if not post or post.get("is_deleted"):
                raise ValueError("Post not found")

            now = datetime.utcnow()
            doc = {
                "post_id": post_id,
                "parent_comment_id": None,
                "author_id": author_id,
                "author_name": author_name,
                "author_avatar": author_avatar,
                "content": content.strip(),
                "created_at": now
            }
            res = self.comments_collection.insert_one(doc)
            comment_id = str(res.inserted_id)

            self.post_model.collection.update_one(
                {"_id": ObjectId(post_id)},
                {"$inc": {"comments_count": 1}}
            )

            # Trigger Notification for post author
            recipient_id = post.get("author_id")
            snippet = f"\"{content.strip()[:30]}...\"" if len(content.strip()) > 30 else f"\"{content.strip()}\""
            self.create_notification(
                recipient_user_id=recipient_id,
                actor_user_id=author_id,
                actor_name=author_name,
                actor_avatar=author_avatar,
                notification_type="comment",
                post_id=post_id,
                comment_id=comment_id,
                message=f"{author_name} commented on your post: {snippet}"
            )

            doc["_id"] = comment_id
            doc["created_at"] = now.isoformat()
            doc["replies"] = []
            return doc
        except Exception as e:
            logger.error(f"Error creating comment for post {post_id}: {e}")
            raise

    def create_reply(self, comment_id: str, author_id: str, author_name: str, content: str, author_avatar: Optional[str] = None) -> Dict[str, Any]:
        """Add a 1-level reply to an existing comment"""
        self._ensure_connection()
        try:
            parent = self.comments_collection.find_one({"_id": ObjectId(comment_id)})
            if not parent:
                raise ValueError("Parent comment not found")

            post_id = parent["post_id"]
            now = datetime.utcnow()
            doc = {
                "post_id": post_id,
                "parent_comment_id": comment_id,
                "author_id": author_id,
                "author_name": author_name,
                "author_avatar": author_avatar,
                "content": content.strip(),
                "created_at": now
            }
            res = self.comments_collection.insert_one(doc)
            reply_id = str(res.inserted_id)

            self.post_model.collection.update_one(
                {"_id": ObjectId(post_id)},
                {"$inc": {"comments_count": 1}}
            )

            # Trigger Notification for parent comment author
            recipient_id = parent.get("author_id")
            snippet = f"\"{content.strip()[:30]}...\"" if len(content.strip()) > 30 else f"\"{content.strip()}\""
            self.create_notification(
                recipient_user_id=recipient_id,
                actor_user_id=author_id,
                actor_name=author_name,
                actor_avatar=author_avatar,
                notification_type="reply",
                post_id=post_id,
                comment_id=reply_id,
                message=f"{author_name} replied to your comment: {snippet}"
            )

            doc["_id"] = reply_id
            doc["created_at"] = now.isoformat()
            doc["replies"] = []
            return doc
        except Exception as e:
            logger.error(f"Error creating reply to comment {comment_id}: {e}")
            raise

    def get_post_comments(self, post_id: str) -> List[Dict[str, Any]]:
        """Get top-level comments for a post with embedded 1-level replies"""
        self._ensure_connection()
        try:
            top_cursor = self.comments_collection.find({
                "post_id": post_id,
                "parent_comment_id": None
            }).sort("created_at", -1)

            top_comments = []
            top_ids = []
            for doc in top_cursor:
                c_id = str(doc["_id"])
                doc["_id"] = c_id
                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                doc["replies"] = []
                top_comments.append(doc)
                top_ids.append(c_id)

            if top_ids:
                reply_cursor = self.comments_collection.find({
                    "post_id": post_id,
                    "parent_comment_id": {"$in": top_ids}
                }).sort("created_at", 1)

                reply_map = {}
                for r_doc in reply_cursor:
                    r_id = str(r_doc["_id"])
                    r_doc["_id"] = r_id
                    p_id = r_doc["parent_comment_id"]
                    if isinstance(r_doc.get("created_at"), datetime):
                        r_doc["created_at"] = r_doc["created_at"].isoformat()
                    r_doc["replies"] = []
                    if p_id not in reply_map:
                        reply_map[p_id] = []
                    reply_map[p_id].append(r_doc)

                for parent_doc in top_comments:
                    parent_doc["replies"] = reply_map.get(parent_doc["_id"], [])

            return top_comments
        except Exception as e:
            logger.error(f"Error fetching comments for post {post_id}: {e}")
            raise

    def delete_comment(self, comment_id: str, user_id: str) -> bool:
        """Delete own comment and its replies, updating post comments_count"""
        self._ensure_connection()
        try:
            target = self.comments_collection.find_one({"_id": ObjectId(comment_id)})
            if not target:
                raise ValueError("Comment not found")

            if target["author_id"] != user_id:
                raise PermissionError("You can only delete your own comment")

            post_id = target["post_id"]
            reply_count = self.comments_collection.count_documents({"parent_comment_id": comment_id})
            total_removed = 1 + reply_count

            self.comments_collection.delete_many({
                "$or": [
                    {"_id": ObjectId(comment_id)},
                    {"parent_comment_id": comment_id}
                ]
            })

            self.post_model.collection.update_one(
                {"_id": ObjectId(post_id)},
                {"$inc": {"comments_count": -total_removed}}
            )

            return True
        except Exception as e:
            logger.error(f"Error deleting comment {comment_id}: {e}")
            raise

    # --- PROFILE & MY POSTS METHODS ---

    def get_user_profile_stats(self, user_id: str) -> Dict[str, int]:
        """Calculate total posts, total likes received, and total comments received"""
        self._ensure_connection()
        try:
            user_posts = list(self.post_model.collection.find({"author_id": user_id, "is_deleted": {"$ne": True}}))
            total_posts = len(user_posts)
            total_likes = sum(p.get("likes_count", 0) for p in user_posts)
            total_comments = sum(p.get("comments_count", 0) for p in user_posts)

            return {
                "total_posts": total_posts,
                "total_likes_received": total_likes,
                "total_comments_received": total_comments
            }
        except Exception as e:
            logger.error(f"Error calculating stats for user {user_id}: {e}")
            return {"total_posts": 0, "total_likes_received": 0, "total_comments_received": 0}

    def get_full_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetch user profile with community stats"""
        self._ensure_connection()
        try:
            user = self.user_model.get_user_profile(user_id)
            if not user:
                return None

            stats = self.get_user_profile_stats(user_id)
            user["stats"] = stats

            if isinstance(user.get("created_at"), datetime):
                user["created_at"] = user["created_at"].isoformat()

            return user
        except Exception as e:
            logger.error(f"Error getting profile for user {user_id}: {e}")
            return None

    def update_profile(self, user_id: str, profile_data: Dict[str, Any]) -> bool:
        """Update farmer profile details in users collection"""
        self._ensure_connection()
        try:
            # Filter out None values
            clean_data = {k: v for k, v in profile_data.items() if v is not None}
            if not clean_data:
                return True
            return self.user_model.update_user_profile(user_id, clean_data)
        except Exception as e:
            logger.error(f"Error updating profile for user {user_id}: {e}")
            raise

    def get_user_posts(self, user_id: str, page: int = 1, limit: int = 10, current_user_id: Optional[str] = None) -> Dict[str, Any]:
        """Fetch posts created by a specific farmer"""
        self._ensure_connection()
        try:
            query = {"author_id": user_id, "is_deleted": {"$ne": True}}
            total_count = self.post_model.collection.count_documents(query)
            skip = (page - 1) * limit

            cursor = self.post_model.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)

            posts = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                likes_list = doc.get("likes", [])
                doc["is_liked_by_me"] = (current_user_id in likes_list) if current_user_id else False

                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                if isinstance(doc.get("updated_at"), datetime):
                    doc["updated_at"] = doc["updated_at"].isoformat()
                posts.append(doc)

            has_more = (skip + len(posts)) < total_count

            return {
                "posts": posts,
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "has_more": has_more
            }
        except Exception as e:
            logger.error(f"Error fetching posts for user {user_id}: {e}")
            raise

    def soft_delete_post(self, post_id: str, user_id: str) -> bool:
        """Soft delete a post owned by user_id"""
        self._ensure_connection()
        try:
            post = self.post_model.get_post_by_id(post_id)
            if not post:
                raise ValueError("Post not found")

            if post["author_id"] != user_id:
                raise PermissionError("You can only delete your own posts")

            res = self.post_model.collection.update_one(
                {"_id": ObjectId(post_id)},
                {"$set": {"is_deleted": True, "deleted_at": datetime.utcnow()}}
            )
            return res.modified_count > 0
        except Exception as e:
            logger.error(f"Error soft deleting post {post_id}: {e}")
            raise

    # --- SEARCH & DISCOVERY METHODS ---

    def search_posts(
        self,
        query_str: Optional[str] = None,
        crop_tag: Optional[str] = None,
        district: Optional[str] = None,
        village: Optional[str] = None,
        date_filter: Optional[str] = None,
        media_type: Optional[str] = None,
        page: int = 1,
        limit: int = 10,
        current_user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Search posts with query and advanced filters"""
        self._ensure_connection()
        try:
            from datetime import timedelta
            query: Dict[str, Any] = {"is_deleted": {"$ne": True}}

            if query_str and query_str.strip():
                clean_q = query_str.strip()
                regex_q = {"$regex": clean_q, "$options": "i"}
                query["$or"] = [
                    {"content": regex_q},
                    {"crop_tag": regex_q},
                    {"author_name": regex_q},
                    {"location": regex_q}
                ]

            if crop_tag and crop_tag.strip().lower() != "all":
                query["crop_tag"] = {"$regex": f"^{crop_tag.strip()}$", "$options": "i"}

            if district and district.strip():
                query["location"] = {"$regex": district.strip(), "$options": "i"}
            if village and village.strip():
                query["location"] = {"$regex": village.strip(), "$options": "i"}

            if date_filter:
                now = datetime.utcnow()
                if date_filter.lower() == "today":
                    query["created_at"] = {"$gte": now - timedelta(days=1)}
                elif date_filter.lower() == "week":
                    query["created_at"] = {"$gte": now - timedelta(days=7)}
                elif date_filter.lower() == "month":
                    query["created_at"] = {"$gte": now - timedelta(days=30)}

            if media_type:
                mt = media_type.lower()
                if mt == "image":
                    query["image_url"] = {"$ne": None}
                elif mt == "video":
                    query["$or"] = [
                        {"video_url": {"$ne": None}},
                        {"youtube_video_id": {"$ne": None}}
                    ]
                elif mt == "text":
                    query["image_url"] = None
                    query["video_url"] = None
                    query["youtube_video_id"] = None

            total_count = self.post_model.collection.count_documents(query)
            skip = (page - 1) * limit
            cursor = self.post_model.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)

            posts = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                likes_list = doc.get("likes", [])
                doc["is_liked_by_me"] = (current_user_id in likes_list) if current_user_id else False
                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                if isinstance(doc.get("updated_at"), datetime):
                    doc["updated_at"] = doc["updated_at"].isoformat()
                posts.append(doc)

            has_more = (skip + len(posts)) < total_count
            return {
                "posts": posts,
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "has_more": has_more
            }
        except Exception as e:
            logger.error(f"Error in search_posts: {e}")
            raise

    def search_farmers(
        self,
        query_str: Optional[str] = None,
        village: Optional[str] = None,
        district: Optional[str] = None,
        page: int = 1,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Search farmer profiles by name, village, or district"""
        self._ensure_connection()
        try:
            users_col = self.db["users"]
            query: Dict[str, Any] = {}

            if query_str and query_str.strip():
                clean_q = query_str.strip()
                regex_q = {"$regex": clean_q, "$options": "i"}
                query["$or"] = [
                    {"full_name": regex_q},
                    {"village": regex_q},
                    {"district": regex_q}
                ]

            if village and village.strip():
                query["village"] = {"$regex": village.strip(), "$options": "i"}
            if district and district.strip():
                query["district"] = {"$regex": district.strip(), "$options": "i"}

            total_count = users_col.count_documents(query)
            skip = (page - 1) * limit
            cursor = users_col.find(query).skip(skip).limit(limit)

            farmers = []
            for u_doc in cursor:
                u_id = str(u_doc["_id"])
                stats = self.get_user_profile_stats(u_id)
                farmers.append({
                    "_id": u_id,
                    "full_name": u_doc.get("full_name", "Farmer"),
                    "profile_image": u_doc.get("profile_image"),
                    "village": u_doc.get("village"),
                    "district": u_doc.get("district"),
                    "state": u_doc.get("state"),
                    "bio": u_doc.get("bio"),
                    "total_posts": stats.get("total_posts", 0),
                    "total_likes_received": stats.get("total_likes_received", 0)
                })

            has_more = (skip + len(farmers)) < total_count
            return {
                "farmers": farmers,
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "has_more": has_more
            }
        except Exception as e:
            logger.error(f"Error in search_farmers: {e}")
            raise

    def get_search_suggestions(self, query_str: str) -> Dict[str, Any]:
        """Get live auto-suggestions for crop tags, locations, and search terms"""
        self._ensure_connection()
        try:
            if not query_str or not query_str.strip():
                return {"suggestions": [], "crop_tags": [], "locations": []}

            clean_q = query_str.strip()
            regex_q = {"$regex": f"^{clean_q}", "$options": "i"}

            tags = self.post_model.collection.distinct("crop_tag", {"crop_tag": regex_q, "is_deleted": {"$ne": True}})
            locs = self.post_model.collection.distinct("location", {"location": regex_q, "is_deleted": {"$ne": True}})
            user_names = self.db["users"].distinct("full_name", {"full_name": regex_q})

            combined_suggestions = list(dict.fromkeys(tags + user_names + locs))[:10]

            return {
                "suggestions": combined_suggestions,
                "crop_tags": tags[:5],
                "locations": locs[:5]
            }
        except Exception as e:
            logger.error(f"Error getting search suggestions: {e}")
            return {"suggestions": [], "crop_tags": [], "locations": []}

    def get_trending_data(self, current_user_id: Optional[str] = None) -> Dict[str, Any]:
        """Get trending crop tags, most active farmers, and recent posts"""
        self._ensure_connection()
        try:
            pipeline = [
                {"$match": {"is_deleted": {"$ne": True}}},
                {"$group": {"_id": "$crop_tag", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
                {"$limit": 8}
            ]
            tag_results = list(self.post_model.collection.aggregate(pipeline))
            trending_tags = [{"tag": r["_id"] or "General", "post_count": r["count"]} for r in tag_results]

            farmer_pipeline = [
                {"$match": {"is_deleted": {"$ne": True}}},
                {"$group": {
                    "_id": "$author_id",
                    "name": {"$first": "$author_name"},
                    "posts_count": {"$sum": 1},
                    "likes_count": {"$sum": "$likes_count"}
                }},
                {"$sort": {"posts_count": -1}},
                {"$limit": 6}
            ]
            farmer_results = list(self.post_model.collection.aggregate(farmer_pipeline))

            active_farmers = []
            for f in farmer_results:
                author_id = f["_id"]
                u_doc = self.user_model.get_user_profile(author_id) or {}
                active_farmers.append({
                    "user_id": author_id,
                    "full_name": f["name"] or u_doc.get("full_name") or "Farmer",
                    "village": u_doc.get("village"),
                    "district": u_doc.get("district"),
                    "profile_image": u_doc.get("profile_image"),
                    "posts_count": f["posts_count"],
                    "likes_count": f["likes_count"]
                })

            recent_feed = self.get_feed(page=1, limit=5, current_user_id=current_user_id)
            recent_posts = recent_feed.get("posts", [])

            return {
                "trending_tags": trending_tags,
                "active_farmers": active_farmers,
                "recent_posts": recent_posts
            }
        except Exception as e:
            logger.error(f"Error fetching trending data: {e}")
            raise

    # --- NOTIFICATION METHODS ---

    def create_notification(
        self,
        recipient_user_id: str,
        actor_user_id: str,
        actor_name: str,
        actor_avatar: Optional[str],
        notification_type: str,
        post_id: Optional[str] = None,
        comment_id: Optional[str] = None,
        message: str = ""
    ) -> Optional[str]:
        """Create a notification (skips if actor is recipient)"""
        self._ensure_connection()
        try:
            if not recipient_user_id or not actor_user_id or str(recipient_user_id) == str(actor_user_id):
                return None

            now = datetime.utcnow()
            doc = {
                "recipient_user_id": str(recipient_user_id),
                "actor_user_id": str(actor_user_id),
                "actor_name": actor_name or "Farmer",
                "actor_avatar": actor_avatar,
                "notification_type": notification_type,
                "post_id": str(post_id) if post_id else None,
                "comment_id": str(comment_id) if comment_id else None,
                "message": message,
                "is_read": False,
                "created_at": now
            }
            res = self.notifications_collection.insert_one(doc)
            return str(res.inserted_id)
        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            return None

    def get_user_notifications(
        self,
        user_id: str,
        page: int = 1,
        limit: int = 10,
        unread_only: bool = False
    ) -> Dict[str, Any]:
        """Retrieve paginated notifications for recipient user"""
        self._ensure_connection()
        try:
            query: Dict[str, Any] = {"recipient_user_id": user_id}
            if unread_only:
                query["is_read"] = False

            total_count = self.notifications_collection.count_documents(query)
            unread_count = self.notifications_collection.count_documents({"recipient_user_id": user_id, "is_read": False})

            skip = (page - 1) * limit
            cursor = self.notifications_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)

            notifications = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                notifications.append(doc)

            has_more = (skip + len(notifications)) < total_count

            return {
                "notifications": notifications,
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "has_more": has_more,
                "unread_count": unread_count
            }
        except Exception as e:
            logger.error(f"Error getting notifications for user {user_id}: {e}")
            raise

    def get_unread_notification_count(self, user_id: str) -> int:
        """Count unread notifications for user"""
        self._ensure_connection()
        try:
            return self.notifications_collection.count_documents({"recipient_user_id": user_id, "is_read": False})
        except Exception as e:
            logger.error(f"Error counting unread notifications for {user_id}: {e}")
            return 0

    def mark_notification_as_read(self, notification_id: str, user_id: str) -> bool:
        """Mark single notification as read"""
        self._ensure_connection()
        try:
            res = self.notifications_collection.update_one(
                {"_id": ObjectId(notification_id), "recipient_user_id": user_id},
                {"$set": {"is_read": True}}
            )
            return res.modified_count > 0
        except Exception as e:
            logger.error(f"Error marking notification {notification_id} as read: {e}")
            raise

    def mark_all_notifications_as_read(self, user_id: str) -> int:
        """Mark all notifications as read for recipient user"""
        self._ensure_connection()
        try:
            res = self.notifications_collection.update_many(
                {"recipient_user_id": user_id, "is_read": False},
                {"$set": {"is_read": True}}
            )
            return res.modified_count
        except Exception as e:
            logger.error(f"Error marking all notifications read for {user_id}: {e}")
            raise

    def delete_notification(self, notification_id: str, user_id: str) -> bool:
        """Delete notification owned by user"""
        self._ensure_connection()
        try:
            res = self.notifications_collection.delete_one(
                {"_id": ObjectId(notification_id), "recipient_user_id": user_id}
            )
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting notification {notification_id}: {e}")
            raise

    # --- MODERATION & SAFETY METHODS ---

    def get_blocked_user_ids(self, user_id: str) -> set:
        """Get set of user IDs blocked by user_id"""
        self._ensure_connection()
        try:
            cursor = self.blocks_collection.find({"blocker_id": user_id}, {"blocked_id": 1})
            return {doc["blocked_id"] for doc in cursor if "blocked_id" in doc}
        except Exception as e:
            logger.error(f"Error getting blocked user IDs for {user_id}: {e}")
            return set()

    def report_post(self, post_id: str, reporter_id: str, reason: str, description: Optional[str] = None) -> str:
        """Report a post for moderation"""
        self._ensure_connection()
        try:
            post = self.post_model.get_post_by_id(post_id)
            if not post or post.get("is_deleted"):
                raise ValueError("Post not found")

            if str(post.get("author_id")) == str(reporter_id):
                raise ValueError("You cannot report your own post")

            existing = self.reports_collection.find_one({
                "reporter_id": reporter_id,
                "target_type": "post",
                "target_id": post_id
            })
            if existing:
                raise ValueError("You have already reported this post")

            now = datetime.utcnow()
            doc = {
                "reporter_id": reporter_id,
                "target_type": "post",
                "target_id": post_id,
                "author_id": post.get("author_id"),
                "reason": reason,
                "description": description.strip() if description else None,
                "status": "pending",
                "created_at": now
            }
            res = self.reports_collection.insert_one(doc)
            report_id = str(res.inserted_id)

            # Increment report count on post
            inc_res = self.post_model.collection.find_one_and_update(
                {"_id": ObjectId(post_id)},
                {"$inc": {"report_count": 1}},
                return_document=True
            )

            # Soft moderation: Hide post if report count >= 5
            if inc_res and inc_res.get("report_count", 0) >= 5:
                self.post_model.collection.update_one(
                    {"_id": ObjectId(post_id)},
                    {"$set": {"is_hidden": True, "moderation_status": "under_review"}}
                )

            return report_id
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error reporting post {post_id}: {e}")
            raise

    def report_comment(self, comment_id: str, reporter_id: str, reason: str, description: Optional[str] = None) -> str:
        """Report a comment for moderation"""
        self._ensure_connection()
        try:
            comment = self.comments_collection.find_one({"_id": ObjectId(comment_id)})
            if not comment:
                raise ValueError("Comment not found")

            if str(comment.get("author_id")) == str(reporter_id):
                raise ValueError("You cannot report your own comment")

            existing = self.reports_collection.find_one({
                "reporter_id": reporter_id,
                "target_type": "comment",
                "target_id": comment_id
            })
            if existing:
                raise ValueError("You have already reported this comment")

            now = datetime.utcnow()
            doc = {
                "reporter_id": reporter_id,
                "target_type": "comment",
                "target_id": comment_id,
                "author_id": comment.get("author_id"),
                "reason": reason,
                "description": description.strip() if description else None,
                "status": "pending",
                "created_at": now
            }
            res = self.reports_collection.insert_one(doc)
            return str(res.inserted_id)
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error reporting comment {comment_id}: {e}")
            raise

    def block_user(self, blocker_id: str, blocked_id: str) -> bool:
        """Block a user"""
        self._ensure_connection()
        try:
            if str(blocker_id) == str(blocked_id):
                raise ValueError("You cannot block yourself")

            existing = self.blocks_collection.find_one({
                "blocker_id": blocker_id,
                "blocked_id": blocked_id
            })
            if existing:
                return True

            now = datetime.utcnow()
            self.blocks_collection.insert_one({
                "blocker_id": blocker_id,
                "blocked_id": blocked_id,
                "created_at": now
            })
            return True
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error blocking user {blocked_id}: {e}")
            raise

    def unblock_user(self, blocker_id: str, blocked_id: str) -> bool:
        """Unblock a user"""
        self._ensure_connection()
        try:
            res = self.blocks_collection.delete_one({
                "blocker_id": blocker_id,
                "blocked_id": blocked_id
            })
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"Error unblocking user {blocked_id}: {e}")
            raise

    def get_blocked_users(self, user_id: str) -> List[Dict[str, Any]]:
        """Get detailed list of blocked users for user_id"""
        self._ensure_connection()
        try:
            cursor = self.blocks_collection.find({"blocker_id": user_id}).sort("created_at", -1)
            results = []
            for doc in cursor:
                b_id = doc.get("blocked_id")
                if not b_id:
                    continue
                profile = self.user_model.get_user_profile(b_id) or {}
                results.append({
                    "user_id": b_id,
                    "full_name": profile.get("full_name") or "Farmer",
                    "village": profile.get("village"),
                    "district": profile.get("district"),
                    "profile_image": profile.get("profile_image"),
                    "blocked_at": doc.get("created_at").isoformat() if isinstance(doc.get("created_at"), datetime) else str(doc.get("created_at"))
                })
            return results
        except Exception as e:
            logger.error(f"Error fetching blocked users for {user_id}: {e}")
            raise

# Singleton instance
community_repository = CommunityRepository()
