// TushiOS ksplash (ISO13 I5): logo su blu notte tra login e desktop,
// stessa faccia di Plymouth e SDDM. Solo QtQuick, nessun effetto:
// gira anche col rendering software imposto in airootfs (ISO6/7).
import QtQuick 2.15

Rectangle {
    id: root
    color: "#070b1e"
    // ksplash imposta stage 1..6 durante l'avvio della sessione.
    property int stage: 1

    Image {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -70
        width: 168
        height: 168
        source: "images/logo.png"
        smooth: true
    }

    Text {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 55
        text: "TushiOS"
        color: "#f8fafc"
        font.family: "Inter"
        font.pixelSize: 34
        font.bold: true
    }

    // Barra sottile gradiente firma, riempita per stage.
    Rectangle {
        id: track
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 105
        width: 280
        height: 6
        radius: 3
        color: "#1e40af"
        opacity: 0.45
    }
    Row {
        anchors.left: track.left
        anchors.verticalCenter: track.verticalCenter
        spacing: 0
        Repeater {
            model: 3
            Rectangle {
                width: Math.max(0, Math.min(280 / 3,
                    280 * root.stage / 6 - index * 280 / 3))
                height: 6
                radius: 3
                color: ["#22d3ee", "#2563eb", "#7c3aed"][index]
            }
        }
    }
}
