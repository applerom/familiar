# START_MODULE_CONTRACT: MOD-READER-GUEST-FEEDS
# PURPOSE: Bind reader pictures and films to approved bytes in the guest edition.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - a story never grants permission to show a paper or a private photograph [review: engine lead]
# - a guest feed's registered crops inherit the full paper's permission [review: engine lead]
# - a sheet marked crops-only is withheld; only its own registered cuts may travel [review: engine lead]
# CHANGES_WITH:
# - MOD-READER-GUEST
# - MOD-PUBLICATION
# :END_MODULE_CONTRACT
from pathlib import Path

from familiar.checks.engine import generated, load, strings
from familiar.desk.film import frame_denial, read_film
from familiar.instance.archive import photograph_rights
from familiar.instance.gallery import photographs
from familiar.instance.writer import reader_media
from familiar.reader.assets import bind_image_origin, catalog, home_media, home_only, image_restrictions, manifest_rows, private_keepsakes

def entry_crops_only(record):
    rights = (record.get('source') or {}).get('rights')
    return isinstance(rights, dict) and rights.get('guest_scan') == 'crops-only'


def may_pass(*rows):
    """Restrictions on the original follow the image into every guest edition."""
    for row in rows:
        if not isinstance(row, dict):
            continue
        if (home_only(row) or row.get('family_only')
                or row.get('permission_status') in ('denied', 'forbidden', 'family-only')
                or row.get('license') in ('family-only', 'no-redistribution')
                or 'для семейного просмотра' in str(row.get('license', '')).casefold()):
            return False
        if not may_pass(row.get('rights'), row.get('origin'), row.get('source')):
            return False
    return True


def private_photos(photos):
    return {name for name, photo in photos.items() if photo.get('unnamed_faces') or photo.get('show') == 'private'}


class Media:
    def __init__(self, instance, branch, words):
        from familiar.desk.photo_choices import guest_media_allowed
        self.instance, self.branch = instance, branch
        self.allowed = guest_media_allowed(instance)
        self.photos = photographs(instance)
        self.rows = manifest_rows(instance)
        withdrawals = branch.withdrawals
        hidden = private_photos(self.photos) | private_keepsakes(instance) | words.withheld_assets | {
            name for name, row in self.rows.items() if not may_pass(row)}
        home, digests = home_media(instance)
        self.hidden, digests = image_restrictions(instance, hidden | home | {s.lstrip('/') for s in withdrawals.assets},
                                                   digests)
        self.blocked = digests | words.withheld_media_digests | withdrawals.digests
        self.assets = {}
        self.sheets = {}
        self.cuts = {}
        self.cropped_papers = set()
        self.closed_sheets = set()

    def restrict_sheet(self, rid, record, asset):
        from .assets import sha256
        from .scans import selected_capture

        if rid not in self.cropped_papers:
            self.cropped_papers.add(rid)
            _, file = selected_capture(self.instance, record)
            if file:
                self.closed_sheets.add(sha256(file))
        row = self.rows.get(asset)
        if row and row.get('kind') != 'crop':
            self.closed_sheets.add(row['sha256'])

    def copy(self, name, *, sheet=None):
        suffix = Path(name).suffix.lower()
        if name in self.hidden or suffix not in ('.png', '.jpg', '.jpeg', '.webp'):
            return None
        if name in self.assets:
            path, raw, dependency = self.assets[name]
            if sheet:
                return path if dependency.get('record') == sheet['record'] else None
            return path if 'record' not in dependency else None
        entry = catalog(self.instance, only=name).get(name)
        if not entry:
            return None
        row, file = entry
        digest = row['sha256']
        origin = row.get('origin')
        original = row.get('source_sha256', row.get('original_sha256'))
        origin_digest = origin.get('sha256') if isinstance(origin, dict) else None
        record = origin.get('record') if isinstance(origin, dict) else None
        if (self.blocked.intersection((digest, original, origin_digest)) or digest in self.closed_sheets
                or row.get('kind') != 'crop' and (record in self.cropped_papers
                                                 or self.closed_sheets.intersection((original, origin_digest)))):
            return None
        if sheet:
            if row['kind'] not in {'home-paper', 'document-scan', 'crop', 'record'}:
                return None
            dependency = sheet.copy()
        else:
            if row['kind'] not in {'ours-drawing', 'generated-reconstruction', 'period-picture', 'image',
                                   'family-photograph', 'photo-restoration', 'photo-treatment'}:
                return None
            dependency = dict(kind='feed-media', records=[])
        dependency.update(asset=name, sha256=digest, source_sha256=original)
        path = 'media/image-' + digest[:24] + suffix
        self.assets[name] = path, reader_media(file, row, name), dependency
        return path

    def sheet(self, asset, sid, rid, record, source, partial):
        from familiar.instance.subjects import unreviewed_group
        from familiar.instance.writer import content_digest, payload_bytes
        from .documents import _rendition
        from .scans import selected_capture

        reference, file = selected_capture(self.instance, record) if not asset else (None, None)
        crops_only = entry_crops_only(record)
        if not asset and not file and not crops_only:
            return None
        row = self.rows.get(asset, {})
        if not self.allowed:
            reason = 'guest images switched off'
        elif not may_pass(record, source, row):
            reason = 'source restricts redistribution'
        elif unreviewed_group(record) or set(row.get('subjects', [])) - self.branch.open:
            reason = 'incomplete reading or unverified group'
        elif crops_only:
            self.cuts[rid] = dict(source=sid, record=rid, imported=False)
            reason = 'guest receives entry crops only'
        elif partial:
            reason = 'incomplete reading or unverified group'
        elif asset:
            sheet = dict(source=sid, record=rid, imported=record.get('kind') == 'import')
            if path := self.copy(asset, sheet=sheet):
                self.sheets[rid] = sheet
                return path
            reason = 'restricted or missing registered scan'
        elif file.suffix.lower() == '.pdf' and not reference.page:
            reason = 'no individual page selected'
        else:
            generated, bindings = {}, {}
            image = _rendition(file, reference, record, reference.locator, generated, bindings, {},
                               withheld=self.blocked | self.closed_sheets)
            if image:
                name = image.lstrip('/')
                raw = payload_bytes(generated[name])
                path = 'media/image-' + content_digest(raw)[:24] + Path(name).suffix
                dependency = dict(kind='capture', record=rid, source=sid, sha256=bindings[name])
                self.assets[name] = path, raw, dependency
                self.sheets[rid] = dict(source=sid, record=rid, imported=False)
                return path
            reason = 'restricted or unreadable capture'
        self.branch.omitted.append(dict(kind='scan', source=sid, reason=reason))
        return None

    def registered_paper(self, asset, rid, sid):
        from .scans import registered_papers

        name = asset.lstrip('/')
        row = self.rows.get(name)
        if not row or set(row.get('subjects', [])) - self.branch.open:
            return ''
        origin = row.get('origin')
        records = set(origin.get('records', ())) if isinstance(origin, dict) else set()
        records.update(record for _, record in registered_papers([row], {sid: rid}))
        return name if records == {rid} else ''

    def paper_asset(self, asset, rid):
        cut = self.cuts.get(rid)
        if asset and (sheet := cut or self.sheets.get(rid)):
            if name := self.registered_paper(asset, rid, sheet['source']):
                if not cut or self.rows[name]['kind'] == 'crop':
                    return self.copy(name, sheet=sheet)

    def picture(self, image, *, where='illustration', whole=False):
        branch = self.branch
        name = image.get('asset', '').lstrip('/')
        if not name:
            return None
        bind_image_origin(self.instance, image)
        if not may_pass(image) or any(image.get(k) for k in ('_document_private', 'family_only', 'unidentified_people', 'subject_living', 'subject_child')):
            return None
        if generated(image) and (image.get('role') == 'document' or not image.get('reconstruction')
                                 or image.get('kind') != 'photo-restoration'
                                 and (image.get('is_portrait') or image.get('role') == 'portrait')):
            return None
        if set(image.get('subjects', [])) - branch.open or set(image.get('owners', [])) - branch.open:
            return None
        origin = self.rows.get(name, {}).get('origin', {})
        origin = origin if isinstance(origin, dict) else {}
        photo = self.photos.get(name)
        if not branch.safe((photo or {}).get('when'), whole=whole) or not branch.safe(
                {k: v for k, v in origin.items() if k in ('date', 'year', 'title', 'caption', 'when')}, whole=whole):
            return None
        if image.get('_image_records') and not set(image['_image_records']) <= branch.documents.keys():
            return None
        if image.get('kind') == 'document-scan' or image.get('photo') is False:
            asset = branch.scans.get('/' + name)
            if not asset:
                for rid in image.get('_image_records', [image.get('record')]):
                    if (whole or rid in self.cuts) and (asset := self.paper_asset(name, rid)):
                        break
        else:
            photo_kinds = {'family-photograph', 'photo-restoration', 'photo-treatment'}
            registered = self.rows.get(name, {}).get('kind')
            if registered == 'image' and not (image.get('photo') or image.get('kind') in
                                               photo_kinds | {'period-picture', 'ours-drawing', 'reconstruction'}):
                return None
            is_photo = photo or registered in photo_kinds or image.get('kind') in photo_kinds or image.get('photo')
            if is_photo:
                rights = photograph_rights(self.instance, dict(image, kind='family-photograph'))
                subjects = set((photo or {}).get('subjects', [])) | set(image.get('subjects', []))
                subjects.update(self.rows.get(name, {}).get('subjects', []))
                if (not self.allowed or not rights or not rights.get('holder')
                        or not rights.get('permissions', {}).get('family_app')
                        or not subjects or subjects - branch.open):
                    return None
            asset = self.copy(name)
            if asset and is_photo:
                self.assets[name][2]['photo'] = True
        if not asset:
            return None
        if image.get('_image_records') and 'records' in self.assets[name][2]:
            self.assets[name][2]['records'] = sorted(image['_image_records'])
        out = {'asset': asset}
        for key in ('title', 'caption', 'alt', 'license', 'disclosure', 'kind', 'credit', 'width', 'height',
                    'reconstruction', 'generated', 'photo', 'small', 'face', 'crop', 'primary'):
            value = branch.names.reading(image.get(key), where, only_full=True)
            if key in image and branch.safe(value, whole=whole):
                out[key] = value
            elif key in ('title', 'caption', 'disclosure') and image.get(key):
                return None
        for key in ('owners', 'subjects'):
            if image.get(key):
                out[key] = [branch.ids[p] for p in image[key] if p in branch.ids]
        for key in ('ours', 'orig'):
            if image.get(key):
                child = self.picture(image[key], whole=whole)
                if not child:
                    return None
                out[key] = child
        if image.get('sign') and (sign := self.picture(image['sign'], whole=whole)):
            out['sign'] = sign
        if image.get('spots') and branch.safe(image['spots'], whole=whole):
            out['spots'] = image['spots']
        if pano := image.get('pano'):
            detail = {k: v for k, v in pano.items() if k != 'asset'}
            panorama = pano['asset'].lstrip('/')
            if branch.safe(detail, whole=whole) and (panorama == name or self.rows.get(panorama, {}).get('kind') in
                                        ('ours-drawing', 'generated-reconstruction')):
                if path := self.copy(panorama):
                    out['pano'] = detail | {'asset': path}
        return out

    def film(self, feed, out):
        path = self.instance.path('feeds') / feed / 'film.json'
        if not path.is_file():
            return
        view, frames, findings, mp4 = read_film(self.instance, feed, path, load(path, {}), {})
        used = set(strings(out))
        for _, _, image in frames:
            asset = self.assets.get(image['asset'].lstrip('/'))
            if (not asset or asset[0] not in used or frame_denial(image, image, self.photos, self.hidden)
                    or set(image.get('subjects', [])) - self.branch.open):
                self.branch.omitted.append(dict(kind='film', feed=feed, reason='frame outside approved material'))
                return
        credits = {field: [{k: v for k, v in row.items() if k != 'url'} for row in view[field]]
                   for field in ('frames', 'music')}
        credits['caption'] = view['caption']
        if not findings and frames and self.branch.safe(credits):
            name = 'media/film-' + out['id'] + '.mp4'
            out['film'] = dict(credits, asset=name, shareable=True)
            self.branch.files[name] = mp4
        else:
            self.branch.omitted.append(dict(kind='film', feed=feed, reason='unapproved sound, frames or credits'))

    def finish(self, graph):
        used = set(strings(graph))
        for path, raw, dependency in self.assets.values():
            if path in used:
                self.branch.files[path] = raw
                self.branch.uses.append(dict(item='guest-media', field='guest-media', person=None,
                                             scan_dependency=dependency))
