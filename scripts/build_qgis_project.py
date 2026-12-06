"""
Buduje projekt QGIS (qgis/speedway-gis.qgz) oraz wydruki map w qgis/ (.png i .pdf):
mapa_torow i strefy_dostepnosci. Wcześniej uruchom import_data.py i spatial_analysis.py.

Uruchomienie (Windows, wymaga QGIS 3.x; zamknij wcześniej okno QGIS):
  & "C:\\Program Files\\QGIS 3.40.11\\bin\\python-qgis-ltr.bat" scripts\\build_qgis_project.py

Warstwy:
  1. Tory żużlowe - punkty z data/speedway.sqlite, symbol zależny od statusu
  2. Województwa  - kartogram: liczba torów liczona na żywo wyrażeniem przestrzennym
  3. Tory ligowe, strefy Woronoja, bufory 25 i 50 km - z data/analizy.gpkg
Zestawy warstw przełącza się w QGIS ikoną oka (Motywy mapy).
Układ projektu: EPSG:2180 (PUWG 1992).
"""

from pathlib import Path

from qgis.core import (
    QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsField, QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsLayoutExporter,
    QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemScaleBar,
    QgsLayoutPoint, QgsLayoutSize, QgsLegendStyle, QgsMapThemeCollection, QgsMarkerSymbol, QgsPalLayerSettings,
    QgsPrintLayout, QgsProject, QgsReferencedRectangle, QgsRendererCategory, QgsRendererRange,
    QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "qgis"


def text_format(size: float, bold: bool = False, buffer: bool = False) -> QgsTextFormat:
    fmt = QgsTextFormat()
    font = QFont("Segoe UI")
    font.setBold(bold)
    fmt.setFont(font)
    fmt.setSize(size)
    fmt.setColor(QColor("#191919"))
    if buffer:
        buf = QgsTextBufferSettings()
        buf.setEnabled(True)
        buf.setSize(0.8)
        buf.setColor(QColor("white"))
        fmt.setBuffer(buf)
    return fmt


def load_layers(project: QgsProject) -> dict:
    """Wczytuje warstwy w kolejności od dołu do góry."""
    analyses = BASE / "data/analizy.gpkg"
    database = f"{BASE / 'data/speedway.sqlite'}|layername=tracks"
    layers = {}
    for key, source, name in [
        ("voiv", str(BASE / "data/raw/wojewodztwa.geojson"), "Województwa: liczba torów"),
        ("buffers", f"{analyses}|layername=bufory", "Odległość od najbliższego toru"),
        ("voronoi", f"{analyses}|layername=strefy_woronoja", "Strefy najbliższego toru (Woronoj)"),
        ("league", database, "Tory ligowe"),
        ("tracks", database, "Tory żużlowe"),
    ]:
        layer = QgsVectorLayer(source, name, "ogr")
        if not layer.isValid():
            raise RuntimeError(f"Nie udało się wczytać warstwy: {name}")
        project.addMapLayer(layer)
        layers[key] = layer
    return layers


def style_voivodeships(voiv, tracks) -> None:
    voiv.addExpressionField(
        f"array_length(overlay_contains('{tracks.id()}', $id))",
        QgsField("liczba_torow", QVariant.Int),
    )
    ranges = []
    for low, high, color, label in [
        (0, 0.5, "#ffffff", "0"), (0.5, 2.5, "#cce3fd", "1–2"),
        (2.5, 4.5, "#9dc8f7", "3–4"), (4.5, 999, "#6aabf1", "5 i więcej"),
    ]:
        symbol = QgsFillSymbol.createSimple(
            {"color": color, "outline_color": "#5c6f82", "outline_width": "0.2"})
        ranges.append(QgsRendererRange(low, high, symbol, label))
    voiv.setRenderer(QgsGraduatedSymbolRenderer("liczba_torow", ranges))


def style_tracks(tracks) -> None:
    def marker(fill, outline, size, width):
        return QgsMarkerSymbol.createSimple({
            "name": "circle", "color": fill, "outline_color": outline,
            "size": str(size), "outline_width": str(width)})

    renderer = QgsCategorizedSymbolRenderer(
        "if(\"status\" IN ('historyczny', 'nieistniejący'), 'dawny', \"status\")", [
            QgsRendererCategory("dawny", marker("#ffffff", "#666666", 2, 0.6), "historyczny, nieistniejący"),
            QgsRendererCategory("okazjonalny", marker("#00b894", "#ffffff", 3.4, 0.4), "okazjonalny"),
            QgsRendererCategory("czynny", marker("#f47230", "#ffffff", 3.4, 0.4), "czynny"),
        ])
    for level, category in enumerate(renderer.categories()):
        symbol = category.symbol().clone()
        symbol.symbolLayer(0).setRenderingPass(level)
        renderer.updateCategorySymbol(level, symbol)
    renderer.setUsingSymbolLevels(True)
    tracks.setRenderer(renderer)

    # Etykiety tylko dla torów ligowych - inaczej mapa byłaby nieczytelna
    labels = QgsPalLayerSettings()
    labels.isExpression = True
    labels.fieldName = "if(\"status\" IN ('czynny', 'okazjonalny') AND \"liga\" <> 'miniżużel', \"miasto\", NULL)"
    labels.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint
    labels.dist = 1
    labels.setFormat(text_format(8, buffer=True))
    tracks.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    tracks.setLabelsEnabled(True)
    tracks.setMapTipTemplate(
        "<b>[% nazwa_stadionu %]</b><br>[% klub %]<br>[% liga %]<br>Tor: [% dlugosc_m %] m, pojemność: [% pojemnosc %]")


def style_analyses(layers: dict) -> None:
    # Bufory: większy promień rysowany pod mniejszym
    buffers = QgsCategorizedSymbolRenderer("promien_km", [
        QgsRendererCategory(km, QgsFillSymbol.createSimple({"color": color, "outline_style": "no"}), f"do {km} km")
        for km, color in ((50, "#cce3fd"), (25, "#84b9f3"))
    ])
    for level, category in enumerate(buffers.categories()):
        symbol = category.symbol().clone()
        symbol.symbolLayer(0).setRenderingPass(level)
        buffers.updateCategorySymbol(level, symbol)
    buffers.setUsingSymbolLevels(True)
    layers["buffers"].setRenderer(buffers)

    layers["voronoi"].renderer().setSymbol(QgsFillSymbol.createSimple(
        {"style": "no", "outline_color": "#191919", "outline_width": "0.35"}))

    # Tory ligowe: im wyższa liga, tym większy i ciemniejszy symbol
    league = layers["league"]
    league.setSubsetString("\"status\" = 'czynny' AND \"liga\" <> 'miniżużel'")
    league.setRenderer(QgsCategorizedSymbolRenderer("liga", [
        QgsRendererCategory(name, QgsMarkerSymbol.createSimple({
            "name": "circle", "color": color, "size": str(size),
            "outline_color": "#ffffff", "outline_width": "0.4"}), name)
        for name, color, size in (
            ("PGE Ekstraliga", "#a63c06", 4.6),
            ("1. Liga Żużlowa", "#f47230", 3.8),
            ("2. Liga Żużlowa", "#f9ae86", 3.2))
    ]))
    found = {f["liga"] for f in league.getFeatures()}
    styled = {c.value() for c in league.renderer().categories()}
    if found != styled:
        raise RuntimeError(f"Zaktualizuj style lig, różnica: {found ^ styled}")
    labels = QgsPalLayerSettings()
    labels.fieldName = "miasto"
    labels.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint
    labels.dist = 1
    labels.setFormat(text_format(8, buffer=True))
    league.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    league.setLabelsEnabled(True)


def add_theme(project, name, visible) -> None:
    """Zapisuje motyw mapy i pozostawia widoczne tylko podane warstwy."""
    root = project.layerTreeRoot()
    for node in root.findLayers():
        node.setItemVisibilityChecked(node.layer() in visible)
    record = QgsMapThemeCollection.MapThemeRecord()
    record.setLayerRecords([QgsMapThemeCollection.MapThemeLayerRecord(layer) for layer in visible])
    project.mapThemeCollection().insert(name, record)


def build_layout(project, name, title, subtitle, map_layers, legend_layers, extent) -> QgsPrintLayout:
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()  # A4 poziomo
    layout.setName(name)
    mm = QgsUnitTypes.LayoutMillimeters

    def place(item, x, y, w=None, h=None):
        layout.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x, y, mm))
        if w:
            item.attemptResize(QgsLayoutSize(w, h, mm))

    map_item = QgsLayoutItemMap(layout)
    place(map_item, 8, 8, 200, 194)
    map_item.setCrs(project.crs())
    map_item.setLayers(map_layers)
    map_item.setKeepLayerSet(True)
    map_item.zoomToExtent(extent)

    def label(text, x, y, w, h, size, bold=False):
        item = QgsLayoutItemLabel(layout)
        item.setText(text)
        item.setTextFormat(text_format(size, bold))
        place(item, x, y, w, h)

    label(title, 214, 14, 78, 22, 20, True)
    label(subtitle, 214, 38, 76, 24, 10)

    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(map_item)
    legend.setAutoUpdateModel(False)
    group = legend.model().rootGroup()
    group.clear()
    for layer in legend_layers:
        group.addLayer(layer)
    for style, size, bold in ((QgsLegendStyle.Subgroup, 10, True), (QgsLegendStyle.SymbolLabel, 9, False)):
        legend.rstyle(style).setTextFormat(text_format(size, bold))
    legend.setResizeToContents(True)
    place(legend, 212, 64)

    bar = QgsLayoutItemScaleBar(layout)
    bar.setLinkedMap(map_item)
    bar.setStyle("Single Box")
    bar.setUnits(QgsUnitTypes.DistanceKilometers)
    bar.setUnitLabel("km")
    bar.setNumberOfSegmentsLeft(0)
    bar.setNumberOfSegments(2)
    bar.setUnitsPerSegment(50)
    bar.setTextFormat(text_format(9))
    place(bar, 212, 160)

    label("Układ współrzędnych: EPSG:2180 (PUWG 1992)\nGranice: PRG, GUGiK\n"
          "Lokalizacje: Wikipedia, OpenStreetMap", 214, 180, 78, 20, 8)
    project.layoutManager().addLayout(layout)
    return layout


def export(layout, stem: str) -> None:
    exporter = QgsLayoutExporter(layout)
    png = QgsLayoutExporter.ImageExportSettings()
    png.dpi = 200
    results = [
        exporter.exportToImage(str(OUT / f"{stem}.png"), png),
        exporter.exportToPdf(str(OUT / f"{stem}.pdf"), QgsLayoutExporter.PdfExportSettings()),
    ]
    if any(r != QgsLayoutExporter.Success for r in results):
        raise RuntimeError(f"Błąd eksportu wydruku {stem}: {results}")


def project_extent(project, voiv):
    extent = QgsCoordinateTransform(voiv.crs(), project.crs(), project).transformBoundingBox(voiv.extent())
    extent.scale(1.02)
    return extent


def main() -> None:
    OUT.mkdir(exist_ok=True)
    project = QgsProject.instance()
    project.setTitle("Speedway GIS - tory żużlowe w Polsce")
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:2180"))
    layers = load_layers(project)
    voiv, tracks = layers["voiv"], layers["tracks"]
    style_voivodeships(voiv, tracks)
    style_tracks(tracks)
    style_analyses(layers)
    extent = project_extent(project, voiv)

    analysis = [layers["league"], layers["voronoi"], layers["buffers"]]
    add_theme(project, "Strefy i dostępność", analysis)
    add_theme(project, "Tory i województwa", [tracks, voiv])

    shares = {f["promien_km"]: f["procent_polski"] for f in layers["buffers"].getFeatures()}
    main_map = build_layout(
        project, "Mapa torów żużlowych A4", "Tory żużlowe\nw Polsce",
        f"{tracks.featureCount()} obiektów: czynne, okazjonalne i historyczne",
        [tracks, voiv], [tracks, voiv], extent)
    analysis_map = build_layout(
        project, "Strefy i dostępność A4", "Dostępność\ntorów ligowych",
        "Część Polski w linii prostej od toru:\n"
        + "\n".join(f"do {km} km: {shares[km]:.1f}%".replace(".", ",") for km in sorted(shares)),
        analysis, analysis, extent)

    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent, project.crs()))
    if not project.write(str(OUT / "speedway-gis.qgz")):
        raise RuntimeError("Nie udało się zapisać projektu QGIS")
    export(main_map, "mapa_torow")
    export(analysis_map, "strefy_dostepnosci")

    print("Suma torów w województwach:", sum(f["liczba_torow"] for f in voiv.getFeatures()))
    print("Zapisano:", OUT)


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    main()
    QgsProject.instance().clear()
    app.exitQgis()
