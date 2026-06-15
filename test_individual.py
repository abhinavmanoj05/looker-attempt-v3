import asyncio, sys
sys.path.insert(0, '.')
from backend.services.osint_engine import EntityProfiler

async def test():
    p = EntityProfiler()
    result = await p.profile_target(
        'name', 'Sai Vishnu M S',
        institution='Marian Engineering College',
        location='Kerala'
    )
    links = result.get('source_links', [])
    entities = result.get('extracted_entities', {})
    print(f"source_links: {len(links)}")
    print(f"github_profiles: {len(result.get('github_profiles', []))}")
    print(f"processing_time: {result.get('metadata', {}).get('processing_time', 'N/A'):.1f}s")
    print("\nTop sources by category:")
    seen_cats = {}
    for sl in links:
        cat = sl.get('category', '?')
        if cat not in seen_cats:
            seen_cats[cat] = []
        seen_cats[cat].append(sl)
    for cat, sls in seen_cats.items():
        print(f"  [{cat}] {len(sls)} results — first: {sls[0].get('title','')[:60]}")
    print("\nExtracted entities (non-empty):")
    for k, v in entities.items():
        if v and k not in ('modus_operandi', 'active_hours'):
            print(f"  {k}: {v[:3]}")
    print("\nCorrelations:")
    for c in result.get('correlated_profiles', []):
        print(f"  {c.get('profile_id')} — {c.get('confidence_score', 0):.0%}")

asyncio.run(test())
