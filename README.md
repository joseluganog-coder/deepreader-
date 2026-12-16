# DeepReader 1.0 experimental
Build via GitHub Actions, DeepReader ARM64. Extract artifact into EASYROMS. Copy books to books/ and launch Tools > DeepReader. No audio initialization. No root changes. Log: /roms/books/deepreader.log.

PDF/XPS/EPUB/FB2/MOBI via MuPDF (AZW3/OXPS experimental); TXT/MD/HTML/DOCX/ODT text extraction; CBZ/ZIP and images via Pillow; RAR/CBR/CBT/CB7/7Z require bsdtar on device; DOC requires antiword, RTF requires unrtf, DJVU requires ddjvu. No DRM. External converters are not bundled. HTML and Word formatting is simplified. PDF text mode extracts whole document; large files may be slow. Search requires keyboard. No cover grid, brightness control, or statistics yet. Controller indices are provisional and may need mapping. Keyboard: arrows, Enter, Esc, Q/E page, +/- zoom, X theme/favorite, Y rotate/filter, L library, R bookmark, Tab contents/search, F1 settings. ARM64 runtime requires glibc compatible with Ubuntu 24.04 build and KMSDRM. No console test yet.

## 1.1
Capas locais em cache (primeira página), teclado virtual, tempo de leitura por livro, margens e espaçamento, brilho visual por sobreposição (não altera backlight). Conversores externos continuam opcionais: antiword, unrtf, ddjvu, bsdtar. Sem DRM. Teste físico ARM64 pendente.
