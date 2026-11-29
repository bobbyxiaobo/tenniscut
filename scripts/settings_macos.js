ObjC.import('AppKit');

function settingsForm(questions) {
    const alert = $.NSAlert.alloc.init;
    alert.messageText = '网球剪辑设置';
    alert.addButtonWithTitle('确认设置');
    alert.addButtonWithTitle('取消');
    const group = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, 332, questions.length * 36));
    let count, draft;
    questions.forEach((question, index) => {
        const y = (questions.length - index - 1) * 36;
        if (question.key === 'minimum_contacts') {
            const label = $.NSTextField.labelWithString('双方合计至少几拍？');
            label.frame = $.NSMakeRect(0, y + 5, 158, 24);
            group.addSubview(label);
            count = $.NSComboBox.alloc.initWithFrame($.NSMakeRect(164, y + 4, 152, 26));
            for (const value of question.options) {
                if (typeof value.value === 'number') count.addItemWithObjectValue(String(value.value));
            }
            count.stringValue = String(question.default);
            group.addSubview(count);
        } else {
            draft = $.NSButton.checkboxWithTitleTargetAction('同时生成可编辑的剪映草稿', null, null);
            draft.frame = $.NSMakeRect(0, y + 4, 330, 26);
            draft.state = question.default ? 1 : 0;
            group.addSubview(draft);
        }
    });
    alert.accessoryView = group;
    return {alert, answers() {
        const values = {};
        if (count) {
            const n = ObjC.unwrap(count.stringValue).trim();
            if (!/^[1-9][0-9]*$/.test(n)) return null;
            values.minimum_contacts = n;
        }
        if (draft) values.generate_jianying_draft = Number(draft.state) === 1;
        return values;
    }};
}

function run(argv) {
    const app = $.NSApplication.sharedApplication;
    app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    app.activateIgnoringOtherApps(true);
    const form = settingsForm(JSON.parse(argv[0]));
    while (Number(form.alert.runModal) === Number($.NSAlertFirstButtonReturn)) {
        const result = form.answers();
        if (result !== null) return JSON.stringify(result);
        form.alert.informativeText = '请输入大于零的整数拍数。';
    }
    return 'null';
}
