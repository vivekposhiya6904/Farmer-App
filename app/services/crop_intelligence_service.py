# app/services/crop_intelligence_service.py
import logging
import math
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from bson import ObjectId
from pymongo import UpdateOne
from app.database.mongodb import get_db

logger = logging.getLogger(__name__)

class CropIntelligenceService:
    """Service for crop price trends, market rankings, alerts, and recommendations"""

    def __init__(self):
        self._db = None

    def _get_db(self):
        if self._db is None:
            self._db = get_db()
        return self._db

    def get_collection(self, name: str):
        return self._get_db()[name]

    def _get_latest_date(self) -> Optional[str]:
        """Gets the absolute latest arrival date in the database chronologically"""
        try:
            col = self.get_collection("crop_prices")
            dates = col.distinct("arrival_date")
            if not dates:
                return None
            parsed_dates = []
            for d in dates:
                try:
                    parsed_dates.append((datetime.strptime(d, "%d/%m/%Y"), d))
                except ValueError:
                    continue
            if not parsed_dates:
                return None
            parsed_dates.sort(key=lambda x: x[0])
            return parsed_dates[-1][1]
        except Exception as e:
            logger.error(f"Error getting latest date: {e}")
            return None

    def calculate_price_stability(self, prices: List[float]) -> float:
        """
        Calculate price stability score between 0.0 and 1.0.
        Higher stability score means lower volatility.
        """
        if not prices or len(prices) < 2:
            return 1.0
        try:
            mean = sum(prices) / len(prices)
            if mean == 0:
                return 1.0
            # Calculate standard deviation
            variance = sum((p - mean) ** 2 for p in prices) / len(prices)
            std_dev = math.sqrt(variance)
            cv = std_dev / mean # Coefficient of variation
            # Map coefficient of variation to stability: lower CV means higher stability
            stability = max(0.0, 1.0 - cv)
            return round(stability, 3)
        except Exception as e:
            logger.error(f"Error calculating stability: {e}")
            return 1.0

    def get_insights(self, commodity: str, district: str) -> Dict[str, Any]:
        """Get precalculated insights from cache, or calculate dynamically on miss"""
        try:
            cache_col = self.get_collection("crop_intelligence_cache")
            cached = cache_col.find_one({"commodity": commodity, "district": district})
            if cached:
                # Remove ObjectId for serialization
                if "_id" in cached:
                    del cached["_id"]
                return cached
        except Exception as e:
            logger.warning(f"Failed to fetch cached crop intelligence: {e}")

        # Fallback: Dynamic dynamic calculation
        logger.info(f"Cache miss: Calculating insights dynamically for {commodity} in {district}")
        return self._generate_insights_for_location(commodity, district)

    def _generate_insights_for_location(self, commodity: str, district: str) -> Dict[str, Any]:
        """Calculate trends, rankings, and recommendations dynamically for a district"""
        col = self.get_collection("crop_prices")
        
        # 1. Fetch chronological history for this commodity and district
        cursor = col.find(
            {"commodity": commodity, "district": district, "state": "Gujarat"},
            {"_id": 0, "arrival_date": 1, "modal_price": 1, "min_price": 1, "max_price": 1, "market": 1}
        )
        
        records = list(cursor)
        if not records:
            return self._empty_insights(commodity, district)

        # Group by date
        date_groups = {}
        for r in records:
            dt_str = r.get("arrival_date")
            p = r.get("modal_price")
            if not dt_str or p is None:
                continue
            if dt_str not in date_groups:
                date_groups[dt_str] = []
            date_groups[dt_str].append(r)

        # Parse dates and sort chronologically
        sorted_dates = []
        for d_str in date_groups.keys():
            try:
                sorted_dates.append((datetime.strptime(d_str, "%d/%m/%Y"), d_str))
            except ValueError:
                continue
        sorted_dates.sort(key=lambda x: x[0])
        
        if len(sorted_dates) < 2:
            # Insufficient chronological history
            latest_group = date_groups[sorted_dates[0][1]] if sorted_dates else []
            latest_price = sum(r.get("modal_price", 0) for r in latest_group) / len(latest_group) if latest_group else 0.0
            return self._empty_insights(commodity, district, latest_price)

        # Compile historical sequence of daily averages
        history_averages = []
        for dt, d_str in sorted_dates:
            group = date_groups[d_str]
            modals = [r.get("modal_price", 0.0) for r in group]
            mins = [r.get("min_price", 0.0) for r in group]
            maxs = [r.get("max_price", 0.0) for r in group]
            history_averages.append({
                "date": dt,
                "date_str": d_str,
                "avg_modal_price": sum(modals) / len(modals),
                "min_price": min(mins) if mins else 0.0,
                "max_price": max(maxs) if maxs else 0.0,
            })

        latest = history_averages[-1]
        prev = history_averages[-2]

        # Calculate daily trend
        daily_change = latest["avg_modal_price"] - prev["avg_modal_price"]
        daily_percent = (daily_change / prev["avg_modal_price"] * 100) if prev["avg_modal_price"] > 0 else 0.0

        # Calculate weekly trend (compare to 7 records ago or oldest available)
        weekly_index = max(0, len(history_averages) - 8)
        weekly_ref = history_averages[weekly_index]
        weekly_change = latest["avg_modal_price"] - weekly_ref["avg_modal_price"]
        weekly_percent = (weekly_change / weekly_ref["avg_modal_price"] * 100) if weekly_ref["avg_modal_price"] > 0 else 0.0

        # Calculate monthly trend (compare to 30 records ago or oldest available)
        monthly_index = max(0, len(history_averages) - 31)
        monthly_ref = history_averages[monthly_index]
        monthly_change = latest["avg_modal_price"] - monthly_ref["avg_modal_price"]
        monthly_percent = (monthly_change / monthly_ref["avg_modal_price"] * 100) if monthly_ref["avg_modal_price"] > 0 else 0.0

        # Trend direction based on weekly change
        if weekly_percent > 1.0:
            direction = "Increasing"
        elif weekly_percent < -1.0:
            direction = "Decreasing"
        else:
            direction = "Stable"

        # General statistics over history (at most 30 days)
        last_30 = history_averages[-30:]
        prices_30 = [item["avg_modal_price"] for item in last_30]
        avg_30 = sum(prices_30) / len(prices_30)
        min_30 = min(item["min_price"] for item in last_30)
        max_30 = max(item["max_price"] for item in last_30)
        stability_score = self.calculate_price_stability(prices_30)

        # 7-day and 30-day moving averages
        ma_7 = sum(p["avg_modal_price"] for p in history_averages[-7:]) / min(7, len(history_averages))
        ma_30 = sum(p["avg_modal_price"] for p in history_averages[-30:]) / min(30, len(history_averages))

        # 2. Rank markets inside this district for the commodity
        ranked_markets = self.get_top_markets(commodity, district)
        best_market_name = ranked_markets[0]["market"] if ranked_markets else "No Market Available"
        best_market_price = ranked_markets[0]["current_price"] if ranked_markets else 0.0

        # 3. Generate Selling Recommendation
        reasons = []
        if direction == "Increasing":
            decision = "Good Time To Sell"
            reasons.append("Crop prices have increased by {:.1f}% over the last week.".format(weekly_percent))
        elif direction == "Decreasing":
            if stability_score < 0.7:
                decision = "Sell Immediately"
                reasons.append("Crop prices are falling rapidly with high volatility ({:.1f}% weekly decrease).".format(weekly_percent))
            else:
                decision = "Wait For Better Price"
                reasons.append("Crop prices have declined but show stability. Consider waiting for a price recovery.")
        else:
            decision = "Hold"
            reasons.append("Crop prices are currently stable (less than 1% price fluctuation).")

        if latest["avg_modal_price"] > ma_7:
            reasons.append("Current average price is above the 7-day moving average.")
        else:
            reasons.append("Current average price is trailing below the 7-day moving average.")

        # Price Insights Summary
        summary = f"{commodity} prices in {district} are currently {direction.lower()}. "
        if direction == "Increasing":
            summary += f"Prices rose by {weekly_percent:.1f}% this week. "
        elif direction == "Decreasing":
            summary += f"Prices dropped by {abs(weekly_percent):.1f}% this week. "
        
        if ranked_markets:
            summary += f"{best_market_name} is currently the best market with a price of ₹{int(best_market_price)}."
        else:
            summary += "No active market records found for this district."

        result = {
            "commodity": commodity,
            "district": district,
            "last_updated": datetime.utcnow().isoformat(),
            "trends": {
                "daily": {
                    "difference": round(daily_change, 2),
                    "percentage_change": round(daily_percent, 2),
                    "direction": "Increasing" if daily_change > 0 else ("Decreasing" if daily_change < 0 else "Stable")
                },
                "weekly": {
                    "difference": round(weekly_change, 2),
                    "percentage_change": round(weekly_percent, 2),
                    "direction": direction
                },
                "monthly": {
                    "difference": round(monthly_change, 2),
                    "percentage_change": round(monthly_percent, 2),
                    "direction": "Increasing" if monthly_change > 0 else ("Decreasing" if monthly_change < 0 else "Stable")
                },
                "moving_averages": {
                    "ma_7": round(ma_7, 2),
                    "ma_30": round(ma_30, 2)
                },
                "statistics_30_days": {
                    "average_price": round(avg_30, 2),
                    "minimum_price": round(min_30, 2),
                    "maximum_price": round(max_30, 2),
                    "stability_score": stability_score
                }
            },
            "best_market": {
                "market": best_market_name,
                "modal_price": best_market_price,
                "reason": f"Highest scores based on Modal Price (₹{int(best_market_price)}) and historical market stability."
            },
            "selling_recommendation": {
                "decision": decision,
                "reasons": reasons
            },
            "insights_summary": summary
        }
        return result

    def _empty_insights(self, commodity: str, district: str, latest_price: float = 0.0) -> Dict[str, Any]:
        return {
            "commodity": commodity,
            "district": district,
            "last_updated": datetime.utcnow().isoformat(),
            "trends": {
                "daily": {"difference": 0.0, "percentage_change": 0.0, "direction": "Stable"},
                "weekly": {"difference": 0.0, "percentage_change": 0.0, "direction": "Stable"},
                "monthly": {"difference": 0.0, "percentage_change": 0.0, "direction": "Stable"},
                "moving_averages": {"ma_7": latest_price, "ma_30": latest_price},
                "statistics_30_days": {"average_price": latest_price, "minimum_price": latest_price, "maximum_price": latest_price, "stability_score": 1.0}
            },
            "best_market": {"market": "N/A", "modal_price": latest_price, "reason": "No historical market data available."},
            "selling_recommendation": {"decision": "Hold", "reasons": ["Insufficient price history to calculate trends."]},
            "insights_summary": f"Insufficient crop price history for {commodity} in {district} to generate detailed insights."
        }

    def get_top_markets(self, commodity: str, district: Optional[str] = None) -> List[Dict[str, Any]]:
        """Rank markets for a given crop/commodity using price, trend, and stability scores"""
        col = self.get_collection("crop_prices")
        
        # 1. Find the latest available date
        latest_date = self._get_latest_date()
        if not latest_date:
            return []

        # 2. Query all records for this commodity on the latest date
        query = {
            "commodity": commodity,
            "arrival_date": latest_date,
            "state": "Gujarat"
        }
        if district:
            query["district"] = district
            
        cursor = col.find(query)
        latest_records = list(cursor)
        if not latest_records:
            return []

        # Find max modal price among these records to normalize
        max_modal = max(r.get("modal_price", 0.0) for r in latest_records)
        if max_modal == 0:
            max_modal = 1.0

        scored_markets = []
        for r in latest_records:
            m_name = r.get("market")
            d_name = r.get("district")
            curr_modal = r.get("modal_price", 0.0)

            # Query past 30 days of data for this market to evaluate stability and trends
            hist_cursor = col.find({
                "commodity": commodity,
                "market": m_name,
                "district": d_name,
                "state": "Gujarat"
            }).sort("arrival_date", -1).limit(30)
            
            hist = list(hist_cursor)
            hist_prices = [doc.get("modal_price", 0.0) for doc in hist]
            hist_prices.reverse() # Sort chronologically (oldest to newest)

            # Calculate price stability
            stability = self.calculate_price_stability(hist_prices)

            # Calculate trend score (direction check over last 7 entries)
            trend_score = 0.5 # Default stable
            percentage_change = 0.0
            if len(hist_prices) >= 2:
                ref_p = hist_prices[max(0, len(hist_prices) - 8)]
                if ref_p > 0:
                    percentage_change = ((curr_modal - ref_p) / ref_p) * 100
                    if percentage_change > 1.0:
                        trend_score = 1.0
                    elif percentage_change < -1.0:
                        trend_score = 0.0

            # Calculate normalized price score
            price_score = curr_modal / max_modal

            # Calculate composite score (out of 100)
            composite_score = (0.5 * price_score + 0.3 * stability + 0.2 * trend_score) * 100

            # Determine recommendation decision
            if composite_score >= 80:
                rec = "Good Time To Sell"
            elif composite_score <= 40:
                rec = "Sell Immediately"
            else:
                rec = "Wait For Better Price"

            scored_markets.append({
                "market": m_name,
                "district": d_name,
                "current_price": curr_modal,
                "average_price": round(sum(hist_prices)/len(hist_prices), 2) if hist_prices else curr_modal,
                "trend_direction": "Increasing" if percentage_change > 1.0 else ("Decreasing" if percentage_change < -1.0 else "Stable"),
                "percentage_change": round(percentage_change, 2),
                "stability_score": stability,
                "score": round(composite_score, 1),
                "recommendation": rec
            })

        # Sort descending by composite score
        scored_markets.sort(key=lambda x: x["score"], reverse=True)
        
        # Add rank
        for idx, item in enumerate(scored_markets, 1):
            item["rank"] = idx

        return scored_markets

    # --- PRICE ALERT ENGINE SUBSCRIPTIONS ---

    def add_subscription(self, user_id: str, commodity: str, price_threshold: float, condition: str, market: Optional[str] = None) -> Dict[str, Any]:
        """Add an alert subscription for a user"""
        col = self.get_collection("crop_subscriptions")
        sub_doc = {
            "user_id": user_id,
            "commodity": commodity.strip().title(),
            "market": market.strip().title() if market else None,
            "price_threshold": float(price_threshold),
            "condition": condition.strip().lower(),
            "is_active": True,
            "created_at": datetime.utcnow()
        }
        try:
            col.insert_one(sub_doc)
            # Remove ObjectId for return serialization
            sub_doc["id"] = str(sub_doc.pop("_id"))
            return sub_doc
        except DuplicateKeyError:
            raise ValueError("Alert subscription already exists.")

    def get_subscriptions(self, user_id: str) -> List[Dict[str, Any]]:
        """List active alert subscriptions for a user"""
        col = self.get_collection("crop_subscriptions")
        cursor = col.find({"user_id": user_id, "is_active": True})
        result = []
        for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            result.append(doc)
        return result

    def delete_subscription(self, user_id: str, sub_id: str) -> bool:
        """Deletes/deactivates an alert subscription"""
        col = self.get_collection("crop_subscriptions")
        try:
            res = col.delete_one({"_id": ObjectId(sub_id), "user_id": user_id})
            return res.deleted_count > 0
        except Exception:
            return False

    # --- FAVORITE CROPS MANAGEMENT ---

    def add_favorite(self, user_id: str, commodity: str) -> Dict[str, Any]:
        """Save favorite crop for a user"""
        col = self.get_collection("favorite_crops")
        commodity_title = commodity.strip().title()
        fav_doc = {
            "user_id": user_id,
            "commodity": commodity_title,
            "created_at": datetime.utcnow()
        }
        try:
            col.insert_one(fav_doc)
            fav_doc["id"] = str(fav_doc.pop("_id"))
            return fav_doc
        except DuplicateKeyError:
            raise ValueError("Crop is already in favorites list.")

    def get_favorites(self, user_id: str) -> List[Dict[str, Any]]:
        """Get favorite crops saved by a user"""
        col = self.get_collection("favorite_crops")
        cursor = col.find({"user_id": user_id})
        result = []
        for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            result.append(doc)
        return result

    def delete_favorite(self, user_id: str, commodity: str) -> bool:
        """Removes a crop from user's favorites"""
        col = self.get_collection("favorite_crops")
        commodity_title = commodity.strip().title()
        res = col.delete_one({"user_id": user_id, "commodity": commodity_title})
        return res.deleted_count > 0

    # --- ALERTS TRIGGERS & RETRIEVALS ---

    def get_alerts(self, user_id: str, limit: int = 20, is_read: Optional[bool] = None) -> List[Dict[str, Any]]:
        """Get triggered alerts for a user"""
        col = self.get_collection("crop_alerts")
        query = {"user_id": user_id}
        if is_read is not None:
            query["is_read"] = is_read
        cursor = col.find(query).sort("created_at", -1).limit(limit)
        result = []
        for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            result.append(doc)
        return result

    def mark_alert_read(self, user_id: str, alert_id: str) -> bool:
        """Mark a triggered alert as read"""
        col = self.get_collection("crop_alerts")
        try:
            res = col.update_one(
                {"_id": ObjectId(alert_id), "user_id": user_id},
                {"$set": {"is_read": True, "updated_at": datetime.utcnow()}}
            )
            return res.modified_count > 0
        except Exception:
            return False

    # --- SCHEDULER INTEL CALCULATIONS & ALERTS ---

    def precalculate_all_insights(self) -> int:
        """Precomputes trends and ranks for all active commodities and districts, caching them"""
        logger.info("Starting scheduled Crop Intelligence precalculation...")
        col = self.get_collection("crop_prices")
        cache_col = self.get_collection("crop_intelligence_cache")
        
        # Pull distinct crops and districts
        commodities = col.distinct("commodity", {"state": "Gujarat"})
        districts = col.distinct("district", {"state": "Gujarat"})
        
        count = 0
        operations = []
        
        for crop in commodities:
            for dist in districts:
                # Check if there is crop data for this district
                exists = col.count_documents({"commodity": crop, "district": dist, "state": "Gujarat"}) > 0
                if not exists:
                    continue
                try:
                    insights = self._generate_insights_for_location(crop, dist)
                    operations.append(UpdateOne(
                        {"commodity": crop, "district": dist},
                        {"$set": insights},
                        upsert=True
                    ))
                    count += 1
                except Exception as e:
                    logger.error(f"Error calculating insights for {crop} in {dist}: {e}")

        if operations:
            try:
                cache_col.bulk_write(operations, ordered=False)
                logger.info(f"Successfully cached crop insights for {count} location pairs.")
            except Exception as e:
                logger.error(f"Failed bulk writing crop intelligence cache: {e}")
        return count

    def process_pending_alerts(self) -> int:
        """Scans active subscriptions and generates alerts on latest price matching"""
        logger.info("Scanning subscriptions to trigger crop price alerts...")
        sub_col = self.get_collection("crop_subscriptions")
        alerts_col = self.get_collection("crop_alerts")
        prices_col = self.get_collection("crop_prices")

        latest_date = self._get_latest_date()
        if not latest_date:
            logger.info("No crop price records found to trigger alerts.")
            return 0

        # Retrieve all active subscriptions
        subscriptions = list(sub_col.find({"is_active": True}))
        if not subscriptions:
            logger.info("No active subscriptions found.")
            return 0

        alerts_triggered = 0
        alert_operations = []

        for sub in subscriptions:
            user_id = sub["user_id"]
            crop = sub["commodity"]
            threshold = sub["price_threshold"]
            cond = sub["condition"]
            market = sub.get("market")

            # Find latest matching prices
            query = {
                "commodity": crop,
                "arrival_date": latest_date,
                "state": "Gujarat"
            }
            if market:
                query["market"] = market

            latest_prices = list(prices_col.find(query))
            for item in latest_prices:
                price = item.get("modal_price", 0.0)
                market_name = item.get("market")
                
                # Check condition
                triggered = False
                if cond == "greater_than" and price > threshold:
                    triggered = True
                elif cond == "less_than" and price < threshold:
                    triggered = True

                if triggered:
                    alert_doc = {
                        "user_id": user_id,
                        "commodity": crop,
                        "market": market_name,
                        "threshold_price": threshold,
                        "current_price": price,
                        "condition": cond,
                        "trigger_date": latest_date,
                        "is_read": False,
                        "message": f"Alert triggered: {crop} price in {market_name} reached ₹{int(price)} ({cond.replace('_', ' ')} ₹{int(threshold)})",
                        "created_at": datetime.utcnow()
                    }
                    # Upsert (using compound unique key index) to prevent multiple duplicate alert documents per day
                    alert_operations.append(UpdateOne(
                        {
                            "user_id": user_id,
                            "commodity": crop,
                            "market": market_name,
                            "threshold_price": threshold,
                            "trigger_date": latest_date
                        },
                        {"$set": alert_doc},
                        upsert=True
                    ))
                    alerts_triggered += 1

        if alert_operations:
            try:
                alerts_col.bulk_write(alert_operations, ordered=False)
                logger.info(f"Successfully processed and triggered {alerts_triggered} crop alerts.")
            except Exception as e:
                logger.error(f"Failed bulk writing crop alerts: {e}")
        return alerts_triggered

# Create global instance
crop_intelligence_service = CropIntelligenceService()
