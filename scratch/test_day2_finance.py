import asyncio
import sys
import os

# Ensure backend directory is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from cost import compute_dd_exposure

async def test_calculations():
    print("="*60)
    print("TESTING D&D COST EXPOSURE CALCULATIONS")
    print("="*60)
    
    # Test cases: (carrier, port, equipment, days)
    test_cases = [
        ("Maersk", "Port of Los Angeles", "Dry 40ft", 4), # Within free days (5 free days)
        ("Maersk", "Port of Los Angeles", "Dry 40ft", 8), # Tier 1: 3 chargeable days @ $150
        ("Maersk", "Port of Los Angeles", "Dry 40ft", 12), # Tier 2: 5 days @ $150 + 2 days @ $250
        ("Hapag-Lloyd", "Port of New York", "Reefer 40ft", 2), # Within free days (3 free days)
        ("Hapag-Lloyd", "Port of New York", "Reefer 40ft", 6), # Tier 1: 3 chargeable days @ $320
        ("Hapag-Lloyd", "Port of New York", "Reefer 40ft", 10), # Tier 2: 4 days @ $320 + 3 days @ $470
    ]
    
    for carrier, port, equip, days in test_cases:
        print(f"\n[+] Case: {carrier} at {port} ({equip}) for {days} days:")
        result = await compute_dd_exposure(None, carrier, port, equip, days)
        print(f"    Total Cost: ${result['amount']:.2f}")
        print(f"    Current Tier Rate: ${result['per_day']:.2f}/day")
        print(f"    Free Days: {result['free_days']}")
        print(f"    Source: {result['source_url']}")
        print(f"    Breakdown: {result['tier_breakdown']}")

if __name__ == "__main__":
    asyncio.run(test_calculations())
