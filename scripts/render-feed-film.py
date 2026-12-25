# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "fonttools", "brotli"]
# ///
"""Render a JSON edit with Pillow and FFmpeg. Times are seconds, boxes are pixels.

A layer's file may be a picture or a clip (.mp4, .mov, .webm): a clip plays from `from` seconds at `speed`
(1 by default) and holds its last frame. `mask` names a grey picture that cuts a clipped layer to a shape.
The edit's `fps` sets the film's frame rate (30 by default; 24 suits clips shot at 24).
"""

import argparse
import io
import json
import subprocess
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import atexit
import shutil

from PIL import Image, ImageColor, ImageDraw, ImageFont


WIDTH, HEIGHT, FPS = 1080, 1350, 30
SIZE = (WIDTH, HEIGHT)
PAPER = '#f3ead8'
DARK = '#1c1a17'


def fraction(elapsed, duration):
    return min(1.0, max(0.0, elapsed / duration)) if duration else 1.0


@lru_cache(maxsize=48)
def picture(path):
    with Image.open(path) as source:
        return source.convert('RGBA')


CLIPS = {}


def clip_frame(path, second):
    """One frame of a clip at the film's rate; the clip is unpacked once."""
    if path not in CLIPS:
        folder = Path(mkdtemp(prefix='film-clip-'))
        atexit.register(shutil.rmtree, folder, True)
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(path), '-vf', f'fps={FPS}',
                        '-q:v', '2', str(folder / '%05d.jpg')], check=True)
        CLIPS[path] = sorted(folder.glob('*.jpg'))
    frames = CLIPS[path]
    with Image.open(frames[min(len(frames) - 1, max(0, round(second * FPS)))]) as source:
        return source.convert('RGBA')


def layer_frame(canvas, layer, elapsed, duration, root):
    start = layer.get('at', 0)
    if elapsed < start or elapsed >= layer.get('until', float('inf')):
        return
    anchor_x, anchor_y, box_width, box_height = layer.get('box', (0, 0, *SIZE))
    if str(layer['file']).lower().endswith(('.mp4', '.mov', '.webm')):
        source = clip_frame(root / layer['file'], layer.get('from', 0) + (elapsed - start) * layer.get('speed', 1))
    else:
        source = picture(root / layer['file'])
    if 'crop' in layer:
        source = source.crop(layer['crop'])
    source_width, source_height = source.size
    ratio_x, ratio_y = box_width / source_width, box_height / source_height
    cover = layer.get('fit') == 'cover'
    scale = max(ratio_x, ratio_y) if cover else min(ratio_x, ratio_y)
    motion = layer.get('motion', {})
    progress = fraction(elapsed - start, motion.get('seconds', duration - start))
    initial, final = motion.get('zoom', [1, 1])
    settle = fraction(elapsed - start, layer.get('settle', 0))
    scale *= (initial + (final - initial) * progress) * (1 + (1 - settle) * 0.06)
    scale = min(1.5, scale)
    center_from, center_to = motion.get('focus', [[.5, .5], [.5, .5]])
    focus_x, focus_y = [a + (b - a) * progress for a, b in zip(center_from, center_to)]
    shift_from, shift_to = motion.get('shift', [[0, 0], [0, 0]])
    shift_x, shift_y = [a + (b - a) * progress for a, b in zip(shift_from, shift_to)]
    resized = source.resize((round(source_width * scale), round(source_height * scale)), Image.Resampling.BICUBIC)
    if cover:
        x = round((box_width - resized.width) * focus_x + shift_x)
        y = round((box_height - resized.height) * focus_y + shift_y)
    else:
        x = round((box_width - resized.width) * .5 + shift_x)
        y = round((box_height - resized.height) * .5 + shift_y)

    for highlight in layer.get('highlights', []):
        left, top, right, bottom = highlight['rect']
        reveal = fraction(elapsed - highlight.get('at', 0), highlight.get('seconds', 0))
        area = tuple(round(v * scale) for v in (left, top, left + (right-left)*reveal, bottom))
        if area[2] > area[0]:
            patch = resized.crop(area)
            colour = Image.new('RGBA', patch.size, '#f4c968')
            resized.paste(Image.blend(patch, colour, .25), area[:2])

    opacity = settle * layer.get('opacity', 1)
    if 'fadeOut' in layer:
        opacity *= 1 - fraction(elapsed - layer['fadeOut'][0], layer['fadeOut'][1])
    if opacity < 1:
        resized.putalpha(resized.getchannel('A').point(lambda alpha: round(alpha * opacity)))
    reveal = fraction(elapsed - start, layer.get('wipe', 0))
    if reveal == 0:
        return
    if reveal < 1:
        resized = resized.crop((0, 0, max(1, round(reveal * resized.width)), resized.height))
    if layer.get('clip', cover):
        window = Image.new('RGBA', (box_width, box_height))
        window.alpha_composite(resized, (x, y))
        if 'mask' in layer:
            shape = picture(root / layer['mask']).convert('L').resize((box_width, box_height))
            window.putalpha(Image.composite(window.getchannel('A'), Image.new('L', window.size, 0), shape))
        canvas.alpha_composite(window, (anchor_x, anchor_y))
    else:
        canvas.alpha_composite(resized, (anchor_x + x, anchor_y + y))


def font_file(path):
    if path.suffix.lower() not in {'.woff', '.woff2'}:
        return path.read_bytes()
    from fontTools.ttLib import TTFont

    stream = io.BytesIO()
    with TTFont(path) as font:
        font.flavor = None
        font.save(stream)
    return stream.getvalue()


@lru_cache(maxsize=64)
def caption_image(lines, font_data, colour, size, subtitle):
    font = ImageFont.truetype(io.BytesIO(font_data), size)
    if 'Weight' in font.getname()[1]:
        font.set_variation_by_name('SemiBold')
    fonts = [font] * len(lines)
    if subtitle:
        lines += (subtitle,)
        fonts.append(ImageFont.truetype(io.BytesIO(font_data), 48))
    height = sum(f.size + 10 for f in fonts) + 24
    img = Image.new('RGBA', (WIDTH, height))
    draw = ImageDraw.Draw(img)
    y = 12
    for line, face in zip(lines, fonts):
        if face.getlength(line) > WIDTH - 100:
            raise ValueError(f'Caption too wide: {line}')
        if colour == '#fff8e9':
            draw.text((WIDTH / 2, y + 3), line, font=face, anchor='mt', fill='#211810', stroke_width=3)
        draw.text((WIDTH / 2, y), line, font=face, anchor='mt', fill=colour)
        y += face.size + 10
    return img


def shot_frame(shot, elapsed, duration, root, font_data):
    background = shot.get('background', DARK)
    canvas = Image.new('RGBA', SIZE, background)
    for layer in shot['layers']:
        layer_frame(canvas, layer, elapsed, duration, root)
    if 'camera' in shot:
        camera = shot['camera']
        initial, final = camera['zoom']
        progress = fraction(elapsed - camera.get('at', 0), camera.get('seconds', duration))
        scale = initial + (final - initial) * progress
        x, y = camera.get('center', (WIDTH / 2, HEIGHT / 2))
        canvas = canvas.transform(SIZE, Image.Transform.AFFINE,
                                  (1 / scale, 0, x * (1 - 1 / scale), 0, 1 / scale, y * (1 - 1 / scale)),
                                  Image.Resampling.BICUBIC, fillcolor=background)

    if 'shade' in shot:
        top, opacity = shot['shade']
        pixels = [round(opacity * 255 * fraction(y-top, HEIGHT-top)) for y in range(HEIGHT)]
        alpha = Image.new('L', (1, HEIGHT))
        alpha.putdata(pixels)
        shade = Image.new('RGBA', SIZE, '#181412')
        shade.putalpha(alpha.resize(SIZE))
        canvas.alpha_composite(shade)
    if 'fadeDark' in shot:
        at, seconds = shot['fadeDark']
        opacity = fraction(elapsed - at, seconds)
        canvas = Image.blend(canvas, Image.new('RGBA', SIZE, DARK), opacity)

    for caption in shot.get('captions', []):
        start, end = caption.get('at', 0), caption.get('until', duration)
        if start <= elapsed < end:
            fade_in, fade_out = caption.get('fade', [.3, .3])
            alpha = min(fraction(elapsed - start, fade_in), fraction(end - elapsed, fade_out))
            colour = '#282018' if caption.get('ink', background == PAPER) else '#fff8e9'
            label = caption_image(tuple(caption['lines']), font_data, colour,
                                  caption.get('size', 70), caption.get('subtitle'))
            if alpha < 1:
                label = label.copy()
                label.putalpha(label.getchannel('A').point(lambda value: round(value * alpha)))
            canvas.alpha_composite(label, (0, caption.get('bottom', 1210) - label.height))
    return canvas


def audio_command(edit, root, duration):
    cuts = edit.get('sound', [])
    if not cuts:
        return [], []
    inputs = []
    filters = []
    tracks = []
    for index, cut in enumerate(cuts, start=1):
        start, length = cut.get('from', 0), cut['length']
        tempo = cut.get('tempo', 1)
        fade_in, fade_out = cut.get('fade', [.1, .2])
        inputs.extend(['-ss', str(start), '-t', str(length * tempo), '-i', str(root / cut['file'])])
        chain = [f'atempo={tempo}', 'aresample=48000', 'aformat=channel_layouts=stereo']
        if 'lowpass' in cut:
            chain.append(f'lowpass=f={cut["lowpass"]}')
        chain.extend([f'volume={cut.get("gain", .6)}', f'atrim=duration={length}'])
        if fade_in:
            chain.append(f'afade=t=in:st=0:d={fade_in}')
        if fade_out:
            chain.append(f'afade=t=out:st={length-fade_out}:d={fade_out}')
        chain.append(f'adelay={round(cut["at"] * 1000)}:all=1')
        label = f'[s{index}]'
        filters.append(f'[{index}:a]' + ','.join(chain) + label)
        tracks.append(label)
    # A silent bed of the film's length carries the mix past the last cut: padding after amix loses its timestamps.
    filters.append(f'anullsrc=channel_layout=stereo:sample_rate=48000,atrim=duration={duration}[bed]')
    filters.append('[bed]' + ''.join(tracks) + f'amix=inputs={len(tracks) + 1}:normalize=0:duration=first,alimiter=limit=0.94[sound]')
    output = ['-filter_complex', ';'.join(filters), '-map', '0:v', '-map', '[sound]', '-c:a', 'aac', '-b:a', '112k']
    return inputs, output


def render(edit, root, font_path, target, max_mb=8, rate=1550):
    global FPS
    FPS = edit.get('fps', FPS)
    shots = edit['shots']
    starts = [round(shot['at'] * FPS) for shot in shots]
    final_frame = round(edit['duration'] * FPS)
    ends = starts[1:] + [final_frame]
    if not starts or starts[0] != 0 or any(a >= b for a, b in zip(starts, ends)):
        raise ValueError('Shots must start at zero and increase until the end of the film')
    durations = [(end - start) / FPS for start, end in zip(starts, ends)]
    font_data = font_file(font_path)
    audio_inputs, audio_output = audio_command(edit, root, final_frame / FPS)
    video = ['-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-maxrate', f'{rate}k',
             '-bufsize', f'{rate + 50}k', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    metadata = [arg for key, value in edit.get('metadata', {}).items() for arg in ('-metadata', f'{key}={value}')]
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
           '-pix_fmt', 'rgb24', '-video_size', f'{WIDTH}x{HEIGHT}', '-framerate', str(FPS), '-i', '-',
           *audio_inputs, *audio_output, *video, *metadata, str(target)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        try:
            for index, shot in enumerate(shots):
                print(f'Shot {index + 1}/{len(shots)}', flush=True)
                transition = shot.get('dissolve', 0)
                if transition and index == 0:
                    raise ValueError('The first shot has no preceding shot to dissolve from')
                outgoing = None
                if transition:
                    outgoing = shot_frame(shots[index-1], durations[index-1], durations[index-1], root, font_data)
                for frame in range(ends[index] - starts[index]):
                    elapsed = frame / FPS
                    canvas = shot_frame(shot, elapsed, durations[index], root, font_data)
                    if outgoing is not None and elapsed < transition:
                        canvas = Image.blend(outgoing, canvas, fraction(elapsed, transition))
                    encoder.stdin.write(canvas.convert('RGB').tobytes())
            encoder.stdin.close()
        except BaseException:
            encoder.kill()
            raise
        if encoder.wait():
            raise RuntimeError(f'FFmpeg exited with {encoder.returncode}')
    if target.stat().st_size > max_mb * 1_000_000:
        raise ValueError(f'Film exceeds {max_mb} MB')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('edit', type=Path)
    args.add_argument('--root', required=True, type=Path)
    args.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1]
                      / 'reader-src/app/assets/Literata.woff2')
    args.add_argument('--out', required=True, type=Path)
    args.add_argument('--max-mb', type=float, default=8, help='refuse a larger file')
    args.add_argument('--rate', type=int, default=1550, help='video ceiling, kbit/s')
    options = args.parse_args()
    edit = json.loads(options.edit.read_text(encoding='utf-8'))
    options.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='film-', dir=options.out.parent) as work:
        candidate = Path(work) / 'film.mp4'
        render(edit, options.root, options.font, candidate, options.max_mb, options.rate)
        candidate.replace(options.out)


if __name__ == '__main__':
    main()
