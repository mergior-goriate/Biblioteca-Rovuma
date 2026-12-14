from io import BytesIO

from django import forms
from PIL import Image, ImageOps


class AppearanceForm(forms.Form):
    display_name = forms.CharField(label="Nome de apresentação", max_length=100, required=False)
    photo = forms.FileField(label="Fotografia", required=False, widget=forms.FileInput(
        attrs={"accept": "image/jpeg,image/png"}
    ))
    remove_photo = forms.BooleanField(label="Remover fotografia", required=False)

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        if not upload:
            return None
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("A fotografia deve ter até 5 MB.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG")) as image:
                if image.width * image.height > 16000000 or getattr(image, "is_animated", False):
                    raise forms.ValidationError("Escolha uma imagem fixa com até 16 megapíxeis.")
                square = ImageOps.fit(ImageOps.exif_transpose(image), (320, 320),
                                      method=Image.Resampling.LANCZOS).convert("RGBA")
                clean = Image.new("RGB", square.size, "white")
                clean.paste(square, mask=square.getchannel("A"))
                output = BytesIO()
                clean.save(output, "JPEG", quality=88)
                return output.getvalue()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            raise forms.ValidationError("Escolha uma fotografia JPEG ou PNG válida.") from exc

    def clean(self):
        data = super().clean()
        if data.get("photo") and data.get("remove_photo"):
            raise forms.ValidationError("Escolha uma nova fotografia ou remova a actual.")
        return data
