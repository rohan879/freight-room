import os
import sys
import json
import asyncio
import argparse
import datetime as dt
from pathlib import Path
from dotenv import load_dotenv

# Ensure backend directory is in path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from database import SessionLocal
from ais_ingestion import Batcher, CaptureWriter, HealthCounter, handle_message
from models import utcnow

# Real container ship details for demo
ANNA_MAERSK_MMSI = 219925000
ANNA_MAERSK_NAME = "ANNA MAERSK"

async def run_replay(file_path: str | None, speed: int):
    print(f"Starting replay feeder (speed multiplier: {speed}x)...")
    
    batcher = Batcher(write_db=True)
    # Disable capture during replay to avoid capturing the replay as a live feed
    capture = CaptureWriter(enabled=False)
    health = HealthCounter()
    
    # Check if a file path is provided and exists
    if file_path and os.path.exists(file_path):
        print(f"Replaying captured data from: {file_path}")
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        prev_ts = None
        for line in lines:
            try:
                raw = json.loads(line.strip())
            except Exception:
                continue
                
            # Parse timestamp to calculate intervals
            meta = raw.get("MetaData") or {}
            time_str = meta.get("time_utc")
            current_ts = None
            if time_str:
                # e.g., "2026-06-16 00:08:02.4 +0000 UTC"
                try:
                    cleaned = time_str.replace(" UTC", "").strip()
                    current_ts = dt.datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S.%f %z")
                except ValueError:
                    try:
                        current_ts = dt.datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S %z")
                    except ValueError:
                        pass
            
            if prev_ts and current_ts:
                interval = (current_ts - prev_ts).total_seconds()
                sleep_dur = max(0.0, interval / speed)
                await asyncio.sleep(sleep_dur)
                
            prev_ts = current_ts
            
            # Override source to replay in the raw payload if possible
            # handle_message writes source='live' by default. 
            # To override to 'replay', we modify handle_message to take source or we update database afterwards.
            # Let's inspect handle_message: it hardcodes 'live'.
            # To fix this, we can run a query to update source of inserted positions to 'replay' after flush,
            # or we can intercept the batcher's staged positions and change source.
            # Let's intercept the batcher's staged positions before flush:
            handle_message(raw, batcher, capture, health)
            
            # Modify source of staged positions in batcher
            for p in batcher._positions:
                p["source"] = "replay"
            for v in batcher._vessels.values():
                v["source"] = "replay"
                
            if batcher.should_flush():
                await batcher.flush()
                
        await batcher.flush()
        print("Replay completed successfully.")
        
    else:
        print("No capture file found or specified. Replaying simulated ANNA MAERSK anchorage dwell sequence...")
        
        # We simulate a sequence of position reports representing ANNA MAERSK at anchor in San Pedro Bay
        # coordinates inside LA/LB anchorage: lat=33.68, lon=-118.20
        # Dwell sequence: 6 reports spaced 10 minutes apart (total 50 minutes dwell, exceeding 45 mins threshold)
        base_time = utcnow() - dt.timedelta(minutes=50)
        
        # 1. Ship Static Data
        static_raw = {
            "MessageType": "ShipStaticData",
            "MetaData": {
                "MMSI": ANNA_MAERSK_MMSI,
                "ShipName": ANNA_MAERSK_NAME,
                "time_utc": base_time.strftime("%Y-%m-%d %H:%M:%S %z")
            },
            "Message": {
                "ShipStaticData": {
                    "Name": ANNA_MAERSK_NAME,
                    "Type": 70, # Cargo
                    "ImoNumber": 9260421,
                    "Dimension": {"A": 150, "B": 200, "C": 20, "D": 20},
                    "Destination": "LOS ANGELES",
                    "Eta": {"Month": base_time.month, "Day": base_time.day, "Hour": 12, "Minute": 0}
                }
            }
        }
        
        handle_message(static_raw, batcher, capture, health)
        for v in batcher._vessels.values():
            v["source"] = "replay"
        await batcher.flush()
        
        # 2. Position Reports sequence (spaced 10 minutes apart, replayed fast)
        for i in range(6):
            ts = base_time + dt.timedelta(minutes=i * 10)
            print(f"  Streaming position report {i+1}/6 at timestamp {ts.strftime('%H:%M:%S')}...")
            
            pos_raw = {
                "MessageType": "PositionReport",
                "MetaData": {
                    "MMSI": ANNA_MAERSK_MMSI,
                    "ShipName": ANNA_MAERSK_NAME,
                    "latitude": 33.68,
                    "longitude": -118.20,
                    "time_utc": ts.strftime("%Y-%m-%d %H:%M:%S %z")
                },
                "Message": {
                    "PositionReport": {
                        "UserID": ANNA_MAERSK_MMSI,
                        "Sog": 0.1,
                        "Cog": 180.0,
                        "NavigationalStatus": 1 # at anchor
                    }
                }
            }
            
            handle_message(pos_raw, batcher, capture, health)
            for p in batcher._positions:
                p["source"] = "replay"
            await batcher.flush()
            
            # Sleep 1 second between streaming reports for demo visibility
            await asyncio.sleep(1.0)
            
        print("Simulated replay sequence finished. Disruption event should now trigger!")

if __name__ == "__main__":
    load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))
    parser = argparse.ArgumentParser(description="Replay captured or simulated AIS data.")
    parser.add_argument("file_path", nargs="?", default=None, help="Path to capture file (JSONL).")
    parser.add_argument("--speed", type=int, default=20, help="Replay speed multiplier.")
    args = parser.parse_args()
    
    asyncio.run(run_replay(args.file_path, args.speed))
