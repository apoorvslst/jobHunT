import asyncio, httpx

async def probe_companies():
    greenhouse_boards = ['groww', 'slice', 'inmobi', 'druva', 'stripe', 'cloudflare', 'datadog', 'razorpay', 'browserstack', 'postman', 'urbancompany', 'swiggy', 'cred', 'meesho', 'hackerrank', 'samsara']
    lever_boards = ['cred', 'meesho', 'fampay', 'zeta', 'atlassian', 'clevertap', 'cars24']
    
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers={'User-Agent': 'Mozilla/5.0'}) as client:
        print('--- Greenhouse Boards ---')
        for b in greenhouse_boards:
            try:
                r = await client.get(f'https://boards-api.greenhouse.io/v1/boards/{b}/jobs?content=true')
                if r.status_code == 200:
                    jobs = r.json().get('jobs', [])
                    early = [j for j in jobs if any(k in j['title'].lower() for k in ['intern', 'grad', 'trainee', 'associate', 'sde 1', 'sde-1', 'engineer'])]
                    print(f'GH [{b}]: Total={len(jobs)}, Engineering/Early={len(early)}')
                    if early:
                        first = early[0]
                        print(f"   Sample: {first['title']} -> {first.get('absolute_url')}")
                else:
                    print(f'GH [{b}]: {r.status_code}')
            except Exception as e:
                print(f'GH [{b}]: {e}')

        print('--- Lever Boards ---')
        for b in lever_boards:
            try:
                r = await client.get(f'https://api.lever.co/v0/postings/{b}?mode=json')
                if r.status_code == 200:
                    jobs = r.json()
                    if isinstance(jobs, list):
                        early = [j for j in jobs if any(k in j['text'].lower() for k in ['intern', 'grad', 'trainee', 'associate', 'sde 1', 'sde-1', 'engineer'])]
                        print(f'Lever [{b}]: Total={len(jobs)}, Engineering/Early={len(early)}')
                        if early:
                            first = early[0]
                            print(f"   Sample: {first['text']} -> {first.get('hostedUrl')}")
                else:
                    print(f'Lever [{b}]: {r.status_code}')
            except Exception as e:
                print(f'Lever [{b}]: {e}')

asyncio.run(probe_companies())
