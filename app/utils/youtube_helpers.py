# app/utils/youtube_helpers.py

def build_youtube_thumbnail_url(video_id: str) -> str:
    """
    Generates the YouTube thumbnail URL using the high-quality format.
    This resolution (hqdefault) is universally available.
    
    Args:
        video_id (str): The YouTube video ID.
        
    Returns:
        str: Constructed thumbnail URL.
    """
    return f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"

def build_youtube_video_url(video_id: str) -> str:
    """
    Generates the YouTube watch URL from a video ID.
    
    Args:
        video_id (str): The YouTube video ID.
        
    Returns:
        str: Constructed YouTube video URL.
    """
    return f"https://www.youtube.com/watch?v={video_id}"
