// AE 26 / 27: run on an empty, unsaved, unmodified project. A working project is refused.
// PROBE_LIST and PROBE_OUT retain their existing meanings. PROBE_QUIET suppresses alerts.
// Default output includes the host's major version. Set PROBE_OUT for two runs of the same host.
(function () {
    var list = $.global.PROBE_LIST || [
        ['Adobe GradientWipe', 'ADBE Gradient Wipe'], ['Adobe LinearWipe', 'ADBE Linear Wipe'],
        ['AE Clouds', 'SphereLabAECloudsH'], ['Meander', 'NewMediaFX Meander'],
        ['Trapcode 3DStroke', 'tc 3DStrokePath'],
        ['Trapcode Shine', 'tc Shine'], ['Trapcode Starglow', 'tc Starglow'], ['Trapcode Geo', 'Geo'],
        ['Trapcode Form', 'tc Form'], ['Trapcode Particular', 'tc Particular'], ['Trapcode Tao', 'tc Tao'],
        ['Trapcode Mir', 'rg Mir'], ['Trapcode Lux', 'tc Lux'], ['Trapcode SoundKeys', 'tc Sound Keys'],
        ['Trapcode Echospace', 'tc Echospace'], ['Trapcode Horizon', 'tc Trapcode Horizon'],
        ['RG VFX Bang', 'rgBang'], ['MB Looks', 'MB LookSuite3'], ['MB Colorista', 'RG MB COLORISTA IV'],
        ['Universe ChromaticGlow', 'Universe_Glow_Chromatic_Glow'], ['Boris BCC3Blur', 'BCC3Blur'],
        ['BCC+Glow Darks', 'BCC_GLOWDARKS'], ['BCC+Glow', 'BCC_GLOW'], ['BCC+Blur', 'BCC_BLUR'],
        ['Sapphire S_Glow', 'S_Glow'], ['PluginEverything DeepGlow2', 'PEDG2'], ['Aquon', 'Aquon']
    ];

    // An ES3 serializer keeps the probe self-contained on hosts without JSON.stringify.
    function encode(value) {
        if (value === null) return 'null';
        var i, items = [], key, part, ch, code;
        if (value instanceof Array) {
            for (i = 0; i < value.length; i++) items.push(encode(value[i]));
            return '[' + items.join(',') + ']';
        }
        if (typeof value === 'object') {
            for (key in value) if (value.hasOwnProperty(key)) items.push(encode(key) + ':' + encode(value[key]));
            return '{' + items.join(',') + '}';
        }
        if (typeof value !== 'string') return String(value);
        part = '"';
        for (i = 0; i < value.length; i++) {
            ch = value.charAt(i); code = value.charCodeAt(i);
            if (ch === '"' || ch === '\\') part += '\\' + ch;
            else if (code < 32 || (code >= 0xd800 && code <= 0xdfff))
                part += '\\u' + ('0000' + code.toString(16)).slice(-4);
            else part += ch;
        }
        return part + '"';
    }

    function properties(parent, prefix, record) {
        var count = parent.numProperties;
        var path, i, child, match, shown, group;
        for (i = 1; i <= count; i++) {
            try {
                child = parent.property(i);
                match = String(child.matchName || '');
                path = prefix.concat([match]);
                shown = String(child.name);
                group = child.propertyType !== PropertyType.PROPERTY;
                record.properties.push({path:path, name:shown, group:group});
                // Legacy readers historically received the first two levels only.
                if (path.length <= 2) record.names.push(shown);
                if (!match) record.readErrors.push({parent:prefix, index:i, error:'missing matchName'});
                if (group) properties(child, path, record);
            } catch (error) {
                record.readErrors.push({parent:prefix, index:i, error:String(error)});
            }
        }
    }

    function notify(message) {
        if (!$.global.PROBE_QUIET) alert(message);
    }

    var prior = app.project;
    if (prior && (prior.file || prior.numItems !== 0 || prior.dirty !== false || prior.renderQueue.numItems !== 0)) {
        notify('请在空白、未保存且未修改的工程中运行探针。现有工程及输出文件均未改动。');
        if ($.global.PROBE_QUIET) throw Error('Probe requires an empty, unnamed, clean project.');
        return;
    }

    var run = {schema:2, app:String(app.version), items:[], complete:false,
        error:'', cleanupError:'', coverage:'property_labels_only',
        requiresUi:['custom_drawn_buttons', 'menu_option_labels', 'plugin_dialogs']};
    var scratch = null;
    try {
        scratch = app.newProject();
        if (!scratch) throw Error('No scratch project created.');
        var comp = scratch.items.addComp('ENCODING_PROBE',1280,720,1,1,24);
        var host = comp.layers.addSolid([0,0,0],'probe',1280,720,1);
        var parade = host.property('ADBE Effect Parade');
        for (var idx = 0; idx < list.length; idx++) {
            var label = list[idx][0], requested = list[idx][1];
            var record = {label:label,match:requested,actualMatch:'',ok:false,shown:'',error:'',
                names:[],properties:[],readErrors:[]};
            var fx = null;
            try {
                fx = parade.addProperty(requested);
                if (!fx) throw Error('Effect could not be added.');
                record.actualMatch = String(fx.matchName || '');
                record.shown = String(fx.name);
                properties(fx, [], record);
                record.ok = true;
            } catch (error) {
                record.error = String(error);
            } finally {
                if (fx) {
                    try { fx.remove(); } catch (cleanup) {
                        record.readErrors.push({parent:[], error:'effect cleanup: ' + String(cleanup)});
                    }
                }
            }
            run.items.push(record);
        }
        run.complete = true;
    } catch (failure) {
        run.error = String(failure);
    } finally {
        if (scratch) {
            try {
                if (app.project !== scratch || scratch.file) throw Error('Scratch project identity changed; left open.');
                if (scratch.close(CloseOptions.DO_NOT_SAVE_CHANGES) === false) throw Error('AE did not close the scratch project.');
            } catch (cleanupFailure) { run.cleanupError = String(cleanupFailure); }
        }
    }

    var major = String(app.version).split('.')[0];
    var file = new File($.global.PROBE_OUT || (Folder.temp.fsName + '/ae_probe_' + major + '.json'));
    file.encoding = 'UTF-8';
    if (!file.open('w')) throw Error('Cannot open probe output: ' + file.fsName);
    try {
        if (!file.write(encode(run))) throw Error('Cannot write probe output: ' + file.fsName);
    } finally { file.close(); }
    notify('探测结果已写入：\n' + file.fsName + (run.error || run.cleanupError ? '\n' + run.error + ' ' + run.cleanupError : ''));
})();

