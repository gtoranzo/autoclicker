# Auto clicker in Python

# AutoClic v0.2.9

**Fecha de publicación:** 2026-12-25

## Novedades

- Automatización del auto-clic
- Barra de 3 Botones
- Intervalo de clic (Min/seg)
- Repeticiones de Clic (x veces)
- Posición del Cursor (Diámetro)
- Clic activos (agragar/eliminar clic)
- Play/pause del Clic
- Cambio de Tecla
- Salvar/Restaurar configutación
- Mustra del proceso en ejecución
- Ayuda
- Donación

### Para empaquetar en un exe la app.

```shell
pyinstaller -w -F --name="AutoClick_0.2.9" --exclude-module numpy --exclude-module PIL --exclude-module unittest --exclude-module pydoc --add-data "cafe.png;." autoclic_0.2.9.py

```

# AutoClic v0.3.0

```shell
pyinstaller -w -F --name="AutoClick_0.3.0" --exclude-module numpy --exclude-module PIL --exclude-module unittest --exclude-module pydoc --add-data "cafe.png;." --add-data "lenguajes.json;." autoclic_0.3.0.py

```

### usar UPX para comprimir el ejecutable

Descarga UPX desde [UPX](https://upx.github.io/) (versión binaria para Windows, descomprime en una carpeta, por ejemplo C:\upx).

Compila indicando la carpeta:

```shell
pyinstaller -w -F --name="AutoClick_0.3.0" ^
  --exclude-module numpy --exclude-module PIL ^
  --add-data "cafe.png;." ^
  --add-data "lenguajes.json;." ^
  --upx-dir="C:\upx" ^
  autoclic.py
```

### Crear un instalador de Windows 64 bits (Program Files)

- El instalador más sencillo y gratuito es [Inno Setup](https://jrsoftware.org/isinfo.php). Pasos:

- Prepara la carpeta de salida: asegúrate de tener "dist\AutoClick_0.3.0.exe" generado por PyInstaller (es de 64 bits si tu Python es 64 bits; verifica con:

python -c "import struct; print(struct.calcsize('P')\*8)" → debe decir 64).

- Instala Inno Setup y abre Inno Setup Compiler.

- Crea un nuevo script (File > New > "Create a new script with the Script Wizard") o pega este .iss:

```iss
[Setup]
AppName=Auto Clicker
AppVersion=0.3.0
DefaultDirName={autopf}\AutoClicker
DefaultGroupName=Auto Clicker
OutputBaseFilename=AutoClick_Setup_0.3.0
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
PrivilegesRequired=admin
WizardStyle=modern

[Files]
Source: "dist\AutoClick_0.3.0.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Auto Clicker"; Filename: "{app}\AutoClick_0.3.0.exe"
Name: "{commondesktop}\Auto Clicker"; Filename: "{app}\AutoClick_0.3.0.exe"

[Run]
Filename: "{app}\AutoClick_0.3.0.exe"; Description: "Iniciar Auto Clicker"; Flags: nowait postinstall skipifsilent

```

Pulsa Compile (F9). Se generará Output\AutoClick_Setup_0.2.7.exe.

Instala en C:\Program Files\AutoClicker (64 bits).

Crea accesos directos en Menú Inicio y Escritorio.

autoclick_config.txt se creará junto al .exe dentro de Program Files\AutoClicker cuando el usuario guarde configuración (por eso PrivilegesRequired=admin o, si prefieres que guarde en %APPDATA%, cambia BASE_DIR en el código a os.getenv("APPDATA"); dime si quieres esa variante).
