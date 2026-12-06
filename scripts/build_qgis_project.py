"""
Buduje projekt QGIS (qgis/speedway-gis.qgz) oraz wydruk mapy (qgis/mapa_torow.png i .pdf).

Uruchomienie (Windows, wymaga QGIS 3.x; zamknij wcześniej okno QGIS):
  & "C:\\Program Files\\QGIS 3.40.11\\bin\\python-qgis-ltr.bat" scripts\\build_qgis_project.py

Warstwy:
  1. Tory żużlowe - punkty z data/speedway.sqlite, symbol zależny od statusu
  2. Województwa  - kartogram: liczba torów liczona na żywo wyrażeniem przestrzennym
Układ projektu: EPSG:2180 (PUWG 1992).
"""

from pathlib import Path

from qgis.core import (
    QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem,
    QgsField, QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsLayoutExporter,
    QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemScaleBar,
    QgsLayoutPoint, QgsLayoutSize, QgsLegendStyle, QgsMarkerSymbol, QgsPalLayerSettings,
    QgsPrintLayout, QgsProject, QgsRendererCategory, QgsRendererRange,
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


def load_layers(project: QgsProject):
    voiv = QgsVectorLayer(str(BASE / "data/raw/wojewodztwa.geojson"), "Województwa: liczba torów", "ogr")
    tracks = QgsVectorLayer(f"{BASE / 'data/speedway.sqlite'}|layername=tracks", "Tory żużlowe", "ogr")
    for layer in (voiv, tracks):
        if not layer.isValid():
            raise RuntimeError(f"Nie udało się wczytać warstwy: {layer.name()}")
        project.addMapLayer(layer)
    return voiv, tracks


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


def build_layout(project, voiv, tracks) -> QgsPrintLayout:
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()  # A4 poziomo
    layout.setName("Mapa torów żużlowych A4")
    mm = QgsUnitTypes.LayoutMillimeters

    def place(item, x, y, w=None, h=None):
        layout.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x, y, mm))
        if w:
            item.attemptResize(QgsLayoutSize(w, h, mm))

    map_item = QgsLayoutItemMap(layout)
    place(map_item, 8, 8, 200, 194)
    map_item.setCrs(project.crs())
    map_item.setLayers([tracks, voiv])
    extent = project_extent(project, voiv)
    map_item.zoomToExtent(extent)

    def label(text, x, y, w, h, size, bold=False):
        item = QgsLayoutItemLabel(layout)
        item.setText(text)
        item.setTextFormat(text_format(size, bold))
        place(item, x, y, w, h)

    label("Tory żużlowe\nw Polsce", 214, 14, 78, 22, 20, True)
    label(f"{tracks.featureCount()} obiektów: czynne, okazjonalne i historyczne", 214, 38, 76, 12, 10)

    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(map_item)
    for style, size, bold in ((QgsLegendStyle.Subgroup, 10, True), (QgsLegendStyle.SymbolLabel, 9, False)):
        legend.rstyle(style).setTextFormat(text_format(size, bold))
    place(legend, 212, 54)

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


def project_extent(project, voiv):
    from qgis.core import QgsCoordinateTransform
    extent = QgsCoordinateTransform(voiv.crs(), project.crs(), project).transformBoundingBox(voiv.extent())
    extent.scale(1.02)
    return extent


def main() -> None:
    OUT.mkdir(exist_ok=True)
    project = QgsProject.instance()
    project.setTitle("Speedway GIS - tory żużlowe w Polsce")
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:2180"))
    voiv, tracks = load_layers(project)
    style_voivodeships(voiv, tracks)
    style_tracks(tracks)
    layout = build_layout(project, voiv, tracks)

    from qgis.core import QgsReferencedRectangle
    project.viewSettings().setDefaultViewExtent(
        QgsReferencedRectangle(project_extent(project, voiv), project.crs()))
    if not project.write(str(OUT / "speedway-gis.qgz")):
        raise RuntimeError("Nie udało się zapisać projektu QGIS")

    exporter = QgsLayoutExporter(layout)
    png = QgsLayoutExporter.ImageExportSettings()
    png.dpi = 200
    results = [
        exporter.exportToImage(str(OUT / "mapa_torow.png"), png),
        exporter.exportToPdf(str(OUT / "mapa_torow.pdf"), QgsLayoutExporter.PdfExportSettings()),
    ]
    if any(r != QgsLayoutExporter.Success for r in results):
        raise RuntimeError(f"Błąd eksportu wydruku: {results}")
    counts = {f["JPT_NAZWA_"]: f["liczba_torow"] for f in voiv.getFeatures()}
    print("Suma torów w województwach:", sum(counts.values()))
    print("Zapisano:", OUT)


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    main()
    QgsProject.instance().clear()
    app.exitQgis()
