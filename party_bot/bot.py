From 8c4d38ecff8a07ce63ef249de5dc821016c85fe3 Mon Sep 17 00:00:00 2001
From: Zhuwei <noreply@example.com>
Date: Sun, 6 Dec 2026 16:09:39 +1100
Subject: [PATCH] Add optional date parameter to /party command

- /party accepts optional date (DD/MM, DD/MM/YYYY, YYYY-MM-DD)
- DD/MM already passed this year rolls to next year
- Bilingual errors for invalid date and past date/time
- Embed shows weekday (and year if not current) for later dates

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01CQnJ6iMBtm6HT4t4YaQvc4
---
 party_bot/bot.py | 133 ++++++++++++++++++++++++++++++++++++++++++++---
 1 file changed, 126 insertions(+), 7 deletions(-)

diff --git a/party_bot/bot.py b/party_bot/bot.py
index 7d29c72..756216e 100644
--- a/party_bot/bot.py
+++ b/party_bot/bot.py
@@ -1,5 +1,6 @@
 import os
 from datetime import datetime, timedelta
+from typing import Optional
 from zoneinfo import ZoneInfo
 
 import discord
@@ -137,6 +138,85 @@ def parse_party_time(time_string: str):
     return start_datetime
 
 
+def parse_party_date_time(date_string: str, time_string: str):
+    """
+    Combine a date and HH:MM into a datetime in PARTY_TIMEZONE.
+
+    Accepted date formats:
+    DD/MM          e.g. 25/12  (if already passed this year -> next year)
+    DD/MM/YYYY     e.g. 25/12/2026
+    YYYY-MM-DD     e.g. 2026-12-25
+
+    Returns (datetime, error_key)
+    error_key: None | "date" | "time" | "past"
+    """
+
+    try:
+        parsed_time = datetime.strptime(
+            time_string,
+            "%H:%M"
+        ).time()
+
+    except ValueError:
+        return None, "time"
+
+    now = datetime.now(PARTY_TIMEZONE)
+    date_string = date_string.strip().replace(".", "/")
+
+    parsed_date = None
+    year_given = True
+
+    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
+        try:
+            parsed_date = datetime.strptime(date_string, fmt).date()
+            break
+        except ValueError:
+            continue
+
+    if parsed_date is None:
+        year_given = False
+        try:
+            day_month = datetime.strptime(
+                f"{date_string}/{now.year}",
+                "%d/%m/%Y"
+            )
+            parsed_date = day_month.date()
+        except ValueError:
+            return None, "date"
+
+    start_datetime = datetime.combine(
+        parsed_date,
+        parsed_time,
+        tzinfo=PARTY_TIMEZONE
+    )
+
+    # DD/MM without a year that has already passed -> next year
+    if not year_given and start_datetime <= now:
+        try:
+            start_datetime = start_datetime.replace(year=now.year + 1)
+        except ValueError:
+            return None, "date"
+
+    if start_datetime <= now:
+        return None, "past"
+
+    return start_datetime, None
+
+
+WEEKDAYS = [
+    "周一 Mon", "周二 Tue", "周三 Wed", "周四 Thu",
+    "周五 Fri", "周六 Sat", "周日 Sun",
+]
+
+
+def format_date_label(dt: datetime, now: datetime):
+    """e.g. '12/12 (周五 Fri)' — adds the year if it isn't this year."""
+    date_text = dt.strftime("%d/%m")
+    if dt.year != now.year:
+        date_text = dt.strftime("%d/%m/%Y")
+    return f"{date_text} ({WEEKDAYS[dt.weekday()]})"
+
+
 def format_party_datetime(dt: datetime):
     """
     Display time with bilingual day label.
@@ -151,7 +231,7 @@ def format_party_datetime(dt: datetime):
         day_text = TEXT["tomorrow"]
 
     else:
-        day_text = dt.strftime("%d/%m")
+        day_text = format_date_label(dt, now)
 
     return f"{day_text} {dt.strftime('%H:%M')}"
 
@@ -166,7 +246,7 @@ def format_local_party_time(start_datetime: datetime, timezone: ZoneInfo):
     elif local_dt.date() == local_today + timedelta(days=1):
         day_text = TEXT["tomorrow"]
     else:
-        day_text = local_dt.strftime("%d/%m")
+        day_text = format_date_label(local_dt, datetime.now(timezone))
 
     return f"{day_text} {local_dt.strftime('%H:%M')}"
 
@@ -1399,6 +1479,10 @@ async def test(
     max_players=(
         "正式人数上限 / Maximum party members, "
         "例如 / e.g. 3 or 10"
+    ),
+    date=(
+        "可选：发车日期 / Optional start date, "
+        "DD/MM 或 DD/MM/YYYY, e.g. 25/12"
     )
 )
 async def party(
@@ -1409,7 +1493,8 @@ async def party(
         int,
         1,
         50
-    ]
+    ],
+    date: Optional[str] = None
 ):
 
     if interaction.guild is None:
@@ -1426,11 +1511,21 @@ async def party(
     # Parse / validate time
     # -------------------------
 
-    start_datetime = parse_party_time(
-        time.strip()
-    )
+    if date and date.strip():
+
+        start_datetime, error = parse_party_date_time(
+            date.strip(),
+            time.strip()
+        )
+
+    else:
+
+        start_datetime = parse_party_time(
+            time.strip()
+        )
+        error = None if start_datetime else "time"
 
-    if start_datetime is None:
+    if error == "time":
 
         await interaction.response.send_message(
             "❌ **时间格式不正确 / Invalid time format**\n\n"
@@ -1443,6 +1538,30 @@ async def party(
 
         return
 
+    if error == "date":
+
+        await interaction.response.send_message(
+            "❌ **日期格式不正确 / Invalid date format**\n\n"
+            "请使用 `DD/MM` 或 `DD/MM/YYYY`\n"
+            "Please use `DD/MM` or `DD/MM/YYYY`\n\n"
+            "例如 / Examples: "
+            "`25/12`, `01/01/2027`",
+            ephemeral=True
+        )
+
+        return
+
+    if error == "past":
+
+        await interaction.response.send_message(
+            "❌ **这个时间已经过去了 / That time is in the past**\n\n"
+            "请输入一个未来的日期和时间。\n"
+            "Please enter a future date and time.",
+            ephemeral=True
+        )
+
+        return
+
     # -------------------------
     # Create party
     # -------------------------
-- 
2.43.0
