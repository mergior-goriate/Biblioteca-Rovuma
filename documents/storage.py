import errno
import os
import shutil

from django.conf import settings

from catalog.sample_assets import PDF_KEYS, asset


def part(upload_id):
    return settings.PRIVATE_ROOT / "incoming" / f"{upload_id}.part"


def original(version_id):
    return settings.PRIVATE_ROOT / "versions" / str(version_id) / "original"


def store_upload(source, destination):
    """Keep the resumable source until the database transaction commits."""
    try:
        os.link(source, destination)
        return
    except OSError as exc:
        # Windows volumes can deny creation of hard links on writable files.
        if exc.errno not in (errno.EXDEV, errno.ENOTSUP, errno.ENOSYS) and getattr(exc, "winerror", None) != 5:
            raise

    size = source.stat().st_size
    if shutil.disk_usage(destination.parent).free < size + settings.DISK_RESERVE_BYTES:
        raise OSError(errno.ENOSPC, "Espaço insuficiente para concluir o carregamento.")
    with source.open("rb") as reader:
        writer = destination.open("xb")
        try:
            with writer:
                shutil.copyfileobj(reader, writer, length=1024 * 1024)
                writer.flush()
                os.fsync(writer.fileno())
        except OSError:
            destination.unlink(missing_ok=True)
            raise


def original_file(version):
    key = PDF_KEYS.get(version.pk)
    if key and version.document.edition.work.is_demo:
        return asset(key, "pdf")
    return original(version.pk)


def reading_pdf(version):
    path = original_file(version)
    return path if version.file_format == "pdf" else path.with_name("reader.pdf")
