// TushiOS SDDM theme — originale, GPL-3.0-or-later.
// Solo QtQuick (Qt 6 / Plasma 6): nessuna dipendenza da SddmComponents,
// così il tema resta semplice e robusto. Grafica originale TushiOS:
// wallpaper "bloom", card vetro calmo surface dark (token palette:
// bg #0D1226, s1 #131A34, line #344270, raggio pannello 26),
// campi a pillola con focus ciano, gradiente solo su avatar/Accedi.
// Accessibilità (audit docs/I18N-A11Y.md §2.4/§2.5): TUTTI i controlli
// sono raggiungibili da tastiera (Tab/Shift+Tab, Invio/Spazio per
// attivare, frecce ←/→ su sessione e layout), con bordo di focus ciano
// 2px e Accessible.name/description/role; l'errore di login è un
// Accessible.AlertMessage (annunciato, non solo shake+colore); il
// layout tastiera in uso è mostrato e cambiabile (oggetto `keyboard`
// del greeter SDDM, se presente).
import QtQuick

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#0d1226"

    // Scala responsiva: stessa composizione da 1366x768 a 4K.
    property real u: Math.max(0.72, Math.min(1.12,
                        Math.min(width / 1600, height / 900)))
    property string fontFamily: (typeof config !== "undefined" && config.fontFamily)
                                ? config.fontFamily : "Inter"
    property int sessionIndex: (typeof sessionModel !== "undefined"
                                && sessionModel.lastIndex >= 0)
                               ? sessionModel.lastIndex : 0
    property bool busy: false
    property bool showPassword: false
    // Nome della sessione selezionata, tenuto aggiornato dal delegate
    // del selettore: serve per l'Accessible.name del selettore stesso.
    property string currentSessionName: ""
    // Testi piccoli mai sotto i 12px, anche quando u scende al minimo
    // 0.72 su schermi piccoli (13*u diventava ~9.4px: illeggibile).
    property real smallFont: Math.max(12, 13 * u)
    // Primo/ultimo pulsante energia visibile: la catena Tab deve saltare
    // i pulsanti nascosti (canSuspend/canReboot/canPowerOff falsi).
    property Item firstPowerButton: suspendButton.visible ? suspendButton
        : (rebootButton.visible ? rebootButton
        : (powerButton.visible ? powerButton : userField))
    property Item lastPowerButton: powerButton.visible ? powerButton
        : (rebootButton.visible ? rebootButton
        : (suspendButton.visible ? suspendButton : layoutButton.visible
           ? layoutButton : sessionButton))

    Image {
        anchors.fill: parent
        source: (typeof config !== "undefined" && config.background)
                ? config.background : "background.png"
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        Accessible.ignored: true   // sfondo decorativo
    }
    // Velo blu notte: contrasto garantito per testo e card.
    Rectangle { anchors.fill: parent; color: "#0d1226"; opacity: 0.35
                Accessible.ignored: true }

    function doLogin() {
        if (root.busy) return
        if (userField.text.length === 0) { userField.forceActiveFocus(); return }
        errorText.text = ""
        root.busy = true
        sddm.login(userField.text, passwordField.text, root.sessionIndex)
    }

    // Attivazione da tastiera condivisa: Invio/Invio tastierino/Spazio.
    function isActivationKey(event) {
        return !event.isAutoRepeat
            && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                || event.key === Qt.Key_Space)
    }

    function toggleShowPassword(refocusPassword) {
        root.showPassword = !root.showPassword
        // Da mouse si torna a scrivere la password; da tastiera il focus
        // resta sul pulsante, così Tab prosegue verso Accedi/sessioni.
        if (refocusPassword) passwordField.forceActiveFocus()
    }

    function cycleSession(step) {
        if (typeof sessionModel === "undefined" || sessionModel.count <= 0)
            return
        var n = sessionModel.count
        root.sessionIndex = ((root.sessionIndex + step) % n + n) % n
    }

    // Layout tastiera dal greeter SDDM: keyboard.layouts è una lista di
    // mappe {shortName, longName}, keyboard.currentLayout l'indice.
    // Se l'oggetto non c'è (anteprima) l'indicatore resta nascosto.
    property bool hasKeyboardLayout:
        typeof keyboard !== "undefined" && !!keyboard.layouts
        && keyboard.layouts.length > 0 && keyboard.currentLayout >= 0
        && keyboard.currentLayout < keyboard.layouts.length
    function layoutEntry() {
        return root.hasKeyboardLayout
            ? keyboard.layouts[keyboard.currentLayout] : null
    }
    function layoutShortName() {
        var e = root.layoutEntry()
        return e && e.shortName ? String(e.shortName).toUpperCase() : ""
    }
    function layoutLongName() {
        var e = root.layoutEntry()
        if (!e) return ""
        return e.longName ? String(e.longName) : root.layoutShortName()
    }
    function cycleLayout(step) {
        if (!root.hasKeyboardLayout || keyboard.layouts.length <= 1) return
        var n = keyboard.layouts.length
        keyboard.currentLayout =
            ((keyboard.currentLayout + step) % n + n) % n
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            errorText.text = qsTr("Accesso non riuscito. Controlla utente e password.")
            passwordField.text = ""
            shake.start()
            passwordField.forceActiveFocus()
        }
        function onLoginSucceeded() { errorText.text = "" }
    }

    // Orologio stile schermata di blocco: ora grande, data sotto.
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 44 * root.u
        spacing: 2 * root.u
        Text {
            id: timeText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#f8fafc"
            font.family: root.fontFamily
            font.pixelSize: 68 * root.u
            font.weight: Font.Light
            style: Text.Raised; styleColor: "#66070b1e"
        }
        Text {
            id: dateText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#a8b3c7"
            font.family: root.fontFamily
            font.pixelSize: 19 * root.u
            style: Text.Raised; styleColor: "#66070b1e"
        }
        function tick() {
            var now = new Date()
            timeText.text = Qt.formatDateTime(now, "hh:mm")
            // Locale esplicito: il greeter non eredita in modo affidabile
            // LANG=it_IT e la data usciva in inglese (bug B-06).
            var d = Qt.locale("it_IT").toString(now, "dddd d MMMM")
            dateText.text = d.charAt(0).toUpperCase() + d.slice(1)
        }
        Component.onCompleted: tick()
        Timer { interval: 5000; running: true; repeat: true
                onTriggered: parent.tick() }
    }

    Rectangle {
        id: card
        width: 440 * root.u
        height: 618 * root.u
        radius: 26 * root.u
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 56 * root.u
        color: "#d9131a34"              // vetro calmo: surface.s1 85% (opaco senza blur)
        border.color: "#344270"        // surface.line, bordo luminoso 1px
        border.width: 1
        transform: Translate { id: shakeT; x: 0 }

        SequentialAnimation {
            id: shake
            NumberAnimation { target: shakeT; property: "x"; to: -10; duration: 55 }
            NumberAnimation { target: shakeT; property: "x"; to: 10; duration: 55 }
            NumberAnimation { target: shakeT; property: "x"; to: -6; duration: 55 }
            NumberAnimation { target: shakeT; property: "x"; to: 0; duration: 55 }
        }

        Image {
            id: logo
            source: "logo.svg"
            width: 76 * root.u; height: 76 * root.u
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top; anchors.topMargin: 30 * root.u
            fillMode: Image.PreserveAspectFit
            smooth: true
            Accessible.ignored: true   // decorativo: il titolo "TushiOS" segue
        }
        Text {
            id: title
            text: "TushiOS"
            color: "#f8fafc"
            font.family: root.fontFamily
            font.pixelSize: 29 * root.u; font.bold: true
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logo.bottom; anchors.topMargin: 10 * root.u
        }

        // Avatar: cerchio gradiente con iniziale dell'utente.
        Rectangle {
            id: avatar
            width: 68 * root.u; height: 68 * root.u
            radius: width / 2
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: title.bottom; anchors.topMargin: 18 * root.u
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#2563eb" }
                GradientStop { position: 1.0; color: "#7c3aed" }
            }
            border.color: "#55ffffff"; border.width: 1
            Accessible.ignored: true   // iniziale decorativa, non un controllo
            Text {
                anchors.centerIn: parent
                text: userField.text.length > 0
                      ? userField.text.charAt(0).toUpperCase() : "T"
                color: "#ffffff"
                font.family: root.fontFamily
                font.pixelSize: 30 * root.u; font.bold: true
                Accessible.ignored: true
            }
        }

        Rectangle {
            id: userBox
            width: 336 * root.u; height: 48 * root.u; radius: 24 * root.u
            color: userField.activeFocus ? "#26ffffff" : "#1affffff"
            border.color: userField.activeFocus ? "#22d3ee" : "#40ffffff"
            border.width: userField.activeFocus ? 2 : 1
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: avatar.bottom; anchors.topMargin: 20 * root.u
            TextInput {
                id: userField
                anchors.fill: parent
                anchors.leftMargin: 16 * root.u; anchors.rightMargin: 16 * root.u
                verticalAlignment: TextInput.AlignVCenter
                color: "#f8fafc"; selectionColor: "#2563eb"
                font.family: root.fontFamily; font.pixelSize: 16 * root.u
                clip: true; enabled: !root.busy
                Accessible.role: Accessible.EditableText
                Accessible.name: qsTr("Utente")
                Accessible.description:
                    qsTr("Nome utente per accedere a TushiOS")
                KeyNavigation.tab: passwordField
                KeyNavigation.backtab: root.lastPowerButton
                onAccepted: passwordField.forceActiveFocus()
            }
            Text {
                anchors.left: parent.left; anchors.leftMargin: 16 * root.u
                anchors.verticalCenter: parent.verticalCenter
                text: qsTr("Utente"); color: "#a8b3c7"
                font.family: root.fontFamily; font.pixelSize: 16 * root.u
                visible: userField.text.length === 0
                // Placeholder visivo: il nome accessibile è sul campo.
                Accessible.ignored: true
            }
            MouseArea { anchors.fill: parent; onClicked: userField.forceActiveFocus() }
        }

        Rectangle {
            id: passwordBox
            width: 336 * root.u; height: 48 * root.u; radius: 24 * root.u
            color: passwordField.activeFocus ? "#26ffffff" : "#1affffff"
            border.color: passwordField.activeFocus ? "#22d3ee" : "#40ffffff"
            border.width: passwordField.activeFocus ? 2 : 1
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: userBox.bottom; anchors.topMargin: 12 * root.u
            TextInput {
                id: passwordField
                anchors.fill: parent
                anchors.leftMargin: 16 * root.u
                anchors.rightMargin: showButton.width + 14 * root.u
                verticalAlignment: TextInput.AlignVCenter
                color: "#f8fafc"; selectionColor: "#2563eb"
                font.family: root.fontFamily; font.pixelSize: 16 * root.u
                clip: true; enabled: !root.busy
                echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                passwordCharacter: "●"
                Accessible.role: Accessible.EditableText
                Accessible.name: qsTr("Password")
                Accessible.description: root.showPassword
                    ? qsTr("Password visibile. Premi Invio per accedere")
                    : qsTr("Password nascosta. Premi Invio per accedere, "
                           + "oppure Tab per il pulsante Mostra")
                KeyNavigation.tab: showButton
                KeyNavigation.backtab: userField
                onAccepted: root.doLogin()
                Keys.onEscapePressed: text = ""
            }
            Text {
                anchors.left: parent.left; anchors.leftMargin: 16 * root.u
                anchors.verticalCenter: parent.verticalCenter
                text: qsTr("Password"); color: "#a8b3c7"
                font.family: root.fontFamily; font.pixelSize: 16 * root.u
                visible: passwordField.text.length === 0
                Accessible.ignored: true
            }
            // Mostra/Nascondi: pulsante vero (Tab + Invio/Spazio), non
            // solo MouseArea. Bordo ciano 2px quando ha il focus.
            Rectangle {
                id: showButton
                width: Math.max(80 * root.u,
                                showLabel.implicitWidth + 28 * root.u)
                height: 36 * root.u; radius: 9 * root.u
                anchors.right: parent.right; anchors.rightMargin: 6 * root.u
                anchors.verticalCenter: parent.verticalCenter
                color: activeFocus || showMouse.containsMouse
                       ? "#26ffffff" : "transparent"
                border.color: activeFocus ? "#22d3ee" : "transparent"
                border.width: 2
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: root.showPassword
                    ? qsTr("Nascondi password") : qsTr("Mostra password")
                Accessible.description: root.showPassword
                    ? qsTr("Nasconde i caratteri della password")
                    : qsTr("Mostra i caratteri della password in chiaro")
                Accessible.onPressAction: root.toggleShowPassword(false)
                KeyNavigation.tab: loginButton
                KeyNavigation.backtab: passwordField
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)) {
                        event.accepted = true
                        root.toggleShowPassword(false)
                    }
                }
                Text {
                    id: showLabel
                    anchors.centerIn: parent
                    text: root.showPassword ? qsTr("Nascondi") : qsTr("Mostra")
                    color: "#67e8f9"
                    font.family: root.fontFamily
                    font.pixelSize: root.smallFont
                    Accessible.ignored: true
                }
                MouseArea {
                    id: showMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.toggleShowPassword(true)
                }
            }
        }

        // Area messaggi ad altezza fissa: la card non "salta" mai.
        // 34u: l'errore di login va a capo su due righe e deve starci
        // senza toccare il pulsante Accedi.
        Item {
            id: messageArea
            width: 336 * root.u; height: 34 * root.u
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: passwordBox.bottom; anchors.topMargin: 8 * root.u
            Text {
                id: capsText
                anchors.centerIn: parent
                text: qsTr("Bloc Maiusc attivo")
                color: "#fcd34d"
                font.family: root.fontFamily; font.pixelSize: root.smallFont
                visible: typeof keyboard !== "undefined" && keyboard.capsLock
                         && errorText.text.length === 0
                // Annunciato quando compare, ignorato quando è nascosto.
                Accessible.role: Accessible.AlertMessage
                Accessible.name: visible ? text : ""
                Accessible.ignored: !visible
            }
            Text {
                id: errorText
                anchors.centerIn: parent
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: "#fca5a5"
                font.family: root.fontFamily; font.pixelSize: root.smallFont
                // Errore annunciato dallo screen reader (AlertMessage +
                // nome che cambia), non affidato a shake e colore.
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
                Accessible.ignored: text.length === 0
            }
        }

        Rectangle {
            id: loginButton
            width: 336 * root.u; height: 50 * root.u; radius: 25 * root.u
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: messageArea.bottom; anchors.topMargin: 6 * root.u
            opacity: root.busy ? 0.65 : 1.0
            border.color: activeFocus ? "#22d3ee" : "transparent"
            border.width: 2
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: root.busy ? qsTr("Accesso in corso…")
                                       : qsTr("Accedi")
            Accessible.description:
                qsTr("Accedi a TushiOS con utente e password inseriti")
            Accessible.onPressAction: root.doLogin()
            KeyNavigation.tab: sessionButton
            KeyNavigation.backtab: showButton
            Keys.onPressed: function(event) {
                if (root.isActivationKey(event)) {
                    event.accepted = true
                    root.doLogin()
                }
            }
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#2563eb" }
                GradientStop { position: 1.0; color: "#7c3aed" }
            }
            Rectangle {
                anchors.fill: parent; radius: parent.radius
                color: "#ffffff"
                opacity: loginMouse.containsMouse && !root.busy ? 0.12 : 0.0
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
            Text {
                anchors.centerIn: parent
                text: root.busy ? qsTr("Accesso in corso…") : qsTr("Accedi")
                color: "#ffffff"
                font.family: root.fontFamily
                font.pixelSize: 17 * root.u; font.bold: true
                Accessible.ignored: true
            }
            MouseArea {
                id: loginMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.doLogin()
            }
        }

        // Selettore sessione + indicatore layout tastiera: clic, Invio/
        // Spazio (avanti) e frecce ←/→ scorrono le scelte disponibili.
        Row {
            id: sessionRow
            spacing: 10 * root.u
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: loginButton.bottom; anchors.topMargin: 20 * root.u
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: qsTr("Sessione")
                color: "#a8b3c7"
                font.family: root.fontFamily; font.pixelSize: root.smallFont
                Accessible.ignored: true   // il nome è sul selettore
            }
            Rectangle {
                id: sessionButton
                width: 152 * root.u; height: 38 * root.u; radius: 19 * root.u
                color: activeFocus || sessionMouse.containsMouse
                       ? "#26ffffff" : "#1affffff"
                border.color: activeFocus ? "#22d3ee" : "#33ffffff"
                border.width: activeFocus ? 2 : 1
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Sessione: %1").arg(
                    root.currentSessionName.length > 0
                        ? root.currentSessionName : qsTr("predefinita"))
                Accessible.description: qsTr(
                    "Premi Invio per passare alla sessione successiva, "
                    + "frecce sinistra e destra per scorrere le sessioni")
                Accessible.onPressAction: root.cycleSession(1)
                KeyNavigation.tab: layoutButton.visible ? layoutButton
                                                         : root.firstPowerButton
                KeyNavigation.backtab: loginButton
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)
                            || event.key === Qt.Key_Right) {
                        event.accepted = true
                        root.cycleSession(1)
                    } else if (event.key === Qt.Key_Left) {
                        event.accepted = true
                        root.cycleSession(-1)
                    }
                }
                Item {
                    anchors.fill: parent
                    Repeater {
                        model: typeof sessionModel !== "undefined"
                               ? sessionModel : null
                        delegate: Text {
                            anchors.centerIn: parent
                            visible: index === root.sessionIndex
                            text: model.name
                            color: "#f8fafc"
                            font.family: root.fontFamily
                            font.pixelSize: root.smallFont
                            elide: Text.ElideRight
                            width: 118 * root.u
                            horizontalAlignment: Text.AlignHCenter
                            Accessible.ignored: true
                            // Tiene aggiornato il nome accessibile.
                            Component.onCompleted: {
                                if (visible) root.currentSessionName = model.name
                            }
                            onVisibleChanged: {
                                if (visible) root.currentSessionName = model.name
                            }
                        }
                    }
                }
                Text {
                    anchors.right: parent.right; anchors.rightMargin: 12 * root.u
                    anchors.verticalCenter: parent.verticalCenter
                    text: "›"; color: "#67e8f9"
                    font.family: root.fontFamily; font.pixelSize: 16 * root.u
                    Accessible.ignored: true
                }
                MouseArea {
                    id: sessionMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.cycleSession(1)
                }
            }
            // Indicatore layout tastiera (es. "IT"): una password creata
            // con un altro layout non deve essere un vicolo cieco muto.
            // Invio/frecce cambiano layout se ce n'è più d'uno.
            Rectangle {
                id: layoutButton
                width: 64 * root.u; height: 38 * root.u; radius: 19 * root.u
                visible: root.hasKeyboardLayout
                color: activeFocus || layoutMouse.containsMouse
                       ? "#26ffffff" : "#1affffff"
                border.color: activeFocus ? "#22d3ee" : "#33ffffff"
                border.width: activeFocus ? 2 : 1
                activeFocusOnTab: visible
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Layout tastiera: %1")
                                     .arg(root.layoutLongName())
                Accessible.description:
                    (root.hasKeyboardLayout && keyboard.layouts.length > 1)
                    ? qsTr("Premi Invio per cambiare layout tastiera")
                    : qsTr("Layout tastiera in uso per utente e password")
                Accessible.onPressAction: root.cycleLayout(1)
                KeyNavigation.tab: root.firstPowerButton
                KeyNavigation.backtab: sessionButton
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)
                            || event.key === Qt.Key_Right) {
                        event.accepted = true
                        root.cycleLayout(1)
                    } else if (event.key === Qt.Key_Left) {
                        event.accepted = true
                        root.cycleLayout(-1)
                    }
                }
                Text {
                    anchors.centerIn: parent
                    text: root.layoutShortName()
                    color: "#f8fafc"
                    font.family: root.fontFamily
                    font.pixelSize: root.smallFont; font.bold: true
                    Accessible.ignored: true
                }
                MouseArea {
                    id: layoutMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.cycleLayout(1)
                }
            }
        }

        Rectangle {
            width: 336 * root.u; height: 1
            color: "#26ffffff"
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: powerRow.top; anchors.bottomMargin: 18 * root.u
            Accessible.ignored: true
        }

        // Energia: pulsanti veri da tastiera (prima solo MouseArea:
        // spegnere/riavviare senza mouse era impossibile).
        Row {
            id: powerRow
            spacing: 10 * root.u
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: 24 * root.u

            Rectangle {
                id: suspendButton
                width: 104 * root.u; height: 42 * root.u; radius: 21 * root.u
                visible: sddm.canSuspend
                color: activeFocus || suspendMouse.containsMouse
                       ? "#26ffffff" : "#14ffffff"
                border.color: activeFocus ? "#22d3ee" : "#2effffff"
                border.width: activeFocus ? 2 : 1
                activeFocusOnTab: visible
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Sospendi")
                Accessible.description: qsTr("Sospendi il computer")
                Accessible.onPressAction: sddm.suspend()
                KeyNavigation.tab: rebootButton.visible ? rebootButton
                    : (powerButton.visible ? powerButton : userField)
                KeyNavigation.backtab: layoutButton.visible ? layoutButton
                                                            : sessionButton
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)) {
                        event.accepted = true
                        sddm.suspend()
                    }
                }
                Text {
                    anchors.centerIn: parent; text: qsTr("Sospendi")
                    color: "#f4f7ff"; font.family: root.fontFamily
                    font.pixelSize: root.smallFont
                    Accessible.ignored: true
                }
                MouseArea {
                    id: suspendMouse; anchors.fill: parent; hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.suspend()
                }
            }
            Rectangle {
                id: rebootButton
                width: 104 * root.u; height: 42 * root.u; radius: 21 * root.u
                visible: sddm.canReboot
                color: activeFocus || rebootMouse.containsMouse
                       ? "#26ffffff" : "#14ffffff"
                border.color: activeFocus ? "#22d3ee" : "#2effffff"
                border.width: activeFocus ? 2 : 1
                activeFocusOnTab: visible
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Riavvia")
                Accessible.description: qsTr("Riavvia il computer")
                Accessible.onPressAction: sddm.reboot()
                KeyNavigation.tab: powerButton.visible ? powerButton : userField
                KeyNavigation.backtab: suspendButton.visible ? suspendButton
                    : (layoutButton.visible ? layoutButton : sessionButton)
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)) {
                        event.accepted = true
                        sddm.reboot()
                    }
                }
                Text {
                    anchors.centerIn: parent; text: qsTr("Riavvia")
                    color: "#f4f7ff"; font.family: root.fontFamily
                    font.pixelSize: root.smallFont
                    Accessible.ignored: true
                }
                MouseArea {
                    id: rebootMouse; anchors.fill: parent; hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.reboot()
                }
            }
            Rectangle {
                id: powerButton
                width: 104 * root.u; height: 42 * root.u; radius: 21 * root.u
                visible: sddm.canPowerOff
                color: activeFocus || powerMouse.containsMouse
                       ? "#33f87171" : "#14ffffff"
                border.color: activeFocus ? "#22d3ee" : "#2effffff"
                border.width: activeFocus ? 2 : 1
                activeFocusOnTab: visible
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Spegni")
                Accessible.description: qsTr("Spegni il computer")
                Accessible.onPressAction: sddm.powerOff()
                KeyNavigation.tab: userField
                KeyNavigation.backtab: rebootButton.visible ? rebootButton
                    : (suspendButton.visible ? suspendButton
                    : (layoutButton.visible ? layoutButton : sessionButton))
                Keys.onPressed: function(event) {
                    if (root.isActivationKey(event)) {
                        event.accepted = true
                        sddm.powerOff()
                    }
                }
                Text {
                    anchors.centerIn: parent; text: qsTr("Spegni")
                    color: "#f4f7ff"; font.family: root.fontFamily
                    font.pixelSize: root.smallFont
                    Accessible.ignored: true
                }
                MouseArea {
                    id: powerMouse; anchors.fill: parent; hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.powerOff()
                }
            }
        }
    }

    Component.onCompleted: {
        if (typeof userModel !== "undefined" && userModel.lastUser)
            userField.text = userModel.lastUser
        if (userField.text.length > 0) passwordField.forceActiveFocus()
        else userField.forceActiveFocus()
    }
}
