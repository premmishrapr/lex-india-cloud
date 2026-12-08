def _resolve_short_thumbnail(thumb_path):
    candidates = []
    if thumb_path:
        candidates.append(Path(thumb_path))
    renders_dir = ROOT / 'renders'
    if renders_dir.exists():
        for p in sorted(renders_dir.glob('t*.jpg'), key=lambda x: x.stat().st_mtime, reverse=True):
            if p not in candidates:
                candidates.append(p)
        for p in sorted(renders_dir.glob('*.jpg'), key=lambda x: x.stat().st_mtime, reverse=True):
            if p not in candidates:
                candidates.append(p)
    for c in candidates:
        if c.exists() and c.stat().st_size > 1024:
            return c
    return None


def upload_youtube_fresh(video_path, thumb_path, plan, topic):
    title = sanitize_yt_text(plan.get('seoTitle') or f"{topic['Case Name']} | Supreme Court #Shorts", 99)
    if '#short' not in title.lower():
        title = (title[:91].rstrip() + ' #Shorts').strip()
    description = sanitize_yt_text(
        plan.get('description') or f"{topic['Case Name']} ({topic.get('Year')}) — Supreme Court Landmark Judgment in Hinglish.",
        4500,
    )
    tags = sanitize_yt_tags(
        plan.get('tags') or ['Supreme Court of India', 'Indian Constitution', 'Landmark Judgments', 'UPSC', 'CLAT', 'YouTube Shorts']
    )
    body = {
        'snippet': {
            'title': title,
            'description': description,
            'tags': tags,
            'categoryId': '27',
            'defaultLanguage': 'hi',
            'defaultAudioLanguage': 'hi',
        },
        'status': {
            'privacyStatus': PRIVACY_STATUS,
            'selfDeclaredMadeForKids': False,
            'embeddable': True,
        },
    }

    resp = None
    last_err = None
    for session_try in (1, 2):
        yt, _ = build_google_clients()
        if not yt:
            raise RuntimeError('Failed to build fresh YouTube client before upload')
        media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True, mimetype='video/mp4')
        req = yt.videos().insert(part='snippet,status', body=body, media_body=media)

        chunk_retries = 0
        any_progress = False
        while resp is None:
            try:
                status, resp = req.next_chunk()
                if status is not None:
                    any_progress = True
                    print(f'YouTube upload progress: {int(status.progress() * 100)}%', flush=True)
                chunk_retries = 0
            except Exception as exc:
                last_err = exc
                if not _is_retryable_error(exc):
                    raise
                chunk_retries += 1
                if chunk_retries > 6:
                    break
                wait = min(30, 3 * chunk_retries)
                print(f'Upload chunk retry {chunk_retries}/6 after {type(exc).__name__}: {exc} (waiting {wait}s)...', flush=True)
                reset_client_sockets(yt)
                time.sleep(wait)
        if resp is not None:
            break
        if any_progress or session_try == 2:
            raise RuntimeError(f'YouTube upload failed after retries: {last_err}') from last_err
        print('Restarting upload session with fresh YouTube client (0% uploaded so far)...', flush=True)
        time.sleep(5)

    vid = resp['id']
    yt_host = '.'.join(['www', 'youtube', 'com'])
    yt_base = clean_http_url(f'https://{yt_host}/watch?v=')
    print(f'Uploaded Short videoId={vid} {yt_base}{vid}', flush=True)

    resolved_thumb = _resolve_short_thumbnail(thumb_path)
    if resolved_thumb:
        time.sleep(4)
        for t_try in (1, 2, 3, 4):
            try:
                yt_thumb, _ = build_google_clients()
                if not yt_thumb:
                    raise RuntimeError('Failed to build fresh YouTube client for thumbnail')
                yt_thumb.thumbnails().set(
                    videoId=vid,
                    media_body=MediaFileUpload(str(resolved_thumb), mimetype='image/jpeg', resumable=False),
                ).execute()
                print(f'Custom thumbnail applied from {resolved_thumb.name} ({resolved_thumb.stat().st_size} bytes)', flush=True)
                break
            except Exception as exc:
                if t_try < 4:
                    print(f'Thumbnail attempt {t_try}/4 failed ({exc}); waiting 8s...', flush=True)
                    time.sleep(8)
                else:
                    print(f'WARNING: Custom thumbnail skipped after 4 tries ({exc}); artifact {resolved_thumb.name} is saved in renders/.', flush=True)
    else:
        print('WARNING: No valid JPEG thumbnail file found in renders/ to attach.', flush=True)
    return vid
