(function () {
    const lineList = document.querySelector('[data-dispense-line-list]');
    const totalForms = document.querySelector('input[name$="-TOTAL_FORMS"]');
    const emptyForm = document.querySelector('[data-empty-dispense-form]');
    const addButton = document.querySelector('[data-add-dispense-line]');

    if (!lineList || !totalForms || !emptyForm || !addButton) {
        return;
    }

    function updateFormIndexes() {
        const lineForms = lineList.querySelectorAll('[data-dispense-line]');
        lineForms.forEach(function (line, index) {
            line.querySelectorAll('[name], [id], label[for]').forEach(function (element) {
                ['name', 'id', 'for'].forEach(function (attribute) {
                    const value = element.getAttribute(attribute);
                    if (value) {
                        element.setAttribute(
                            attribute,
                            value.replace(/form-\d+-/g, 'form-' + index + '-')
                        );
                    }
                });
            });
        });
        totalForms.value = lineForms.length;
    }

    addButton.addEventListener('click', function () {
        const index = Number(totalForms.value);
        const html = emptyForm.innerHTML.replace(/__prefix__/g, String(index));
        lineList.insertAdjacentHTML('beforeend', html);
        totalForms.value = index + 1;
    });

    lineList.addEventListener('click', function (event) {
        const removeButton = event.target.closest('[data-remove-dispense-line]');
        if (!removeButton) {
            return;
        }

        const lines = lineList.querySelectorAll('[data-dispense-line]');
        if (lines.length <= 1) {
            lines[0].querySelectorAll('input, select, textarea').forEach(function (field) {
                field.value = '';
            });
            return;
        }

        removeButton.closest('[data-dispense-line]').remove();
        updateFormIndexes();
    });
})();
