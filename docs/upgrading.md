# Upgrading Familiar

Familiar is in active development. There is no compatibility promise until a
stable version. A form change updates the readers and rewrites the families
the maintainers run in the same change. Prepare and validate the rewrite
before writing and restore every affected file if a write fails. Drop the old
form after the rewrite. We keep neither old readers nor a migration chain.

If you installed an older tag, keep a backup of the whole family directory,
including `.state/` and `.secrets/`. Reinstall the tag you want and check your
instance against its forms.

```sh
uv tool install --reinstall "familiar[images] @ git+https://github.com/applerom/familiar@vX.Y.Z"
familiar --root ./family instance check
familiar --root ./family desk build
```

If a stored form has changed, use the current forms for your data or reinstall
the previous tag to continue with the old form. Derived outputs can be built
again. For an AWS desk, run `desk provision` before the next `desk publish`.
