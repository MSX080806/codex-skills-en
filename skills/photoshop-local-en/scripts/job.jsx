(function (settings) {
    var old = app.documents.length ? app.activeDocument : null;
    var prefs = app.preferences, units = prefs.rulerUnits, types = prefs.typeUnits;
    var dialogs = app.displayDialogs, fg = app.foregroundColor, bg = app.backgroundColor;
    var doc = null, read = null, kit = {assets:settings.assets};
    var px = function(n) { return new UnitValue(n, "px"); };
    function color(hex) {
        var value = new SolidColor();
        value.rgb.hexValue = hex.replace(/^#/, "");
        return value;
    }
    kit.color = color;
    kit.polygon = function (name, points, hex, opacity) {
        var layer = doc.artLayers.add();
        layer.name = name;
        doc.selection.select(points, SelectionType.REPLACE, 0, true);
        doc.selection.fill(color(hex));
        doc.selection.deselect();
        if (opacity !== undefined) layer.opacity = opacity;
        return layer;
    };
    kit.rect = function (name,x,y,w,h,hex,opacity) {
        return kit.polygon(name, [[x,y],[x+w,y],[x+w,y+h],[x,y+h]],hex,opacity);
    };
    kit.text = function(name, str, x, y, height, hex, font) {
        var layer = doc.artLayers.add();
        layer.kind = LayerKind.TEXT;
        var t = layer.textItem;
        t.contents = str;
        if (font) {
            t.font = font;
            if (t.font !== font) throw Error("Font unavailable: " + font);
        }
        t.size = new UnitValue(height * 72 / doc.resolution, "pt");
        t.position = [px(x),px(y)];
        t.color = color(hex);
        layer.name = name;
        return layer;
    };
    kit.place = function(index, name) {
        var file = new File(settings.assets[index]);
        if (!file.exists) throw Error("Missing supplied asset " + index);
        var id = charIDToTypeID, d = new ActionDescriptor();
        d.putPath(id("null"), file);
        d.putEnumerated(id("FTcs"),id("QCSt"),id("Qcsa"));
        executeAction(id("Plc "),d,DialogModes.NO);
        var layer = doc.activeLayer;
        layer.name = name;
        return layer;
    };
    function tree(container,depth) {
        var lines = [];
        for(var i=0; i<container.layers.length; i++) {
            var l = container.layers[i], group = l.typename === "LayerSet";
            var kind = group ? "GROUP" : String(l.kind).replace(/^LayerKind\./,"");
            lines.push([depth,kind,l.visible?1:0,encodeURIComponent(l.name)].join("|"));
            if(group) lines = lines.concat(tree(l,depth+1));
        }
        return lines;
    }
    function size(d) {
        return Math.round(d.width.as("px")) + "|" + Math.round(d.height.as("px"));
    }
    /*EDIT_FUNCTION*/
    try {
        app.displayDialogs = DialogModes.NO;
        prefs.rulerUnits = Units.PIXELS;
        prefs.typeUnits = TypeUnits.PIXELS;
        if(settings.source) doc = app.open(new File(settings.source));
        else doc = app.documents.add(px(settings.size[0]),px(settings.size[1]),settings.dpi,
                    "PS-Job",NewDocumentMode.RGB,DocumentFill.TRANSPARENT);
        edit(doc,kit);
        app.activeDocument = doc;
        var layers = tree(doc,0).join("\n"), dimensions = size(doc);
        var psd = new PhotoshopSaveOptions();
        psd.layers = true;
        psd.embedColorProfile = true;
        doc.saveAs(new File(settings.psd),psd,true,Extension.LOWERCASE);
        doc.close(SaveOptions.DONOTSAVECHANGES);
        doc = null;
        read = app.open(new File(settings.psd));
        if (tree(read,0).join("\n") !== layers || dimensions !== size(read))
            throw Error("Layer hierarchy, names, types, visibility or dimensions changed on reopen");
        var reply = "OK|" + dimensions + "|" + read.resolution + "\n" + layers;
        if (read.mode !== DocumentMode.RGB) read.changeMode(ChangeMode.RGB);
        if (read.bitsPerChannel !== BitsPerChannelType.EIGHT)
            read.bitsPerChannel = BitsPerChannelType.EIGHT;
        var png = new PNGSaveOptions();
        png.interlaced = false;
        read.saveAs(new File(settings.png),png,true,Extension.LOWERCASE);
        return reply;
    } catch (e) {
        return "Photoshop line " + e.line + " | " + e.message;
    } finally {
        if(read) try { read.close(SaveOptions.DONOTSAVECHANGES); } catch(ignore1) {}
        if(doc) try { doc.close(SaveOptions.DONOTSAVECHANGES); } catch(ignore2) {}
        if(old) try { app.activeDocument = old; } catch(ignore3) {}
        prefs.rulerUnits = units;
        prefs.typeUnits = types;
        app.foregroundColor = fg;
        app.backgroundColor = bg;
        app.displayDialogs = dialogs;
    }
})(/*JOB_PARAMS*/);
