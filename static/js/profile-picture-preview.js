document.addEventListener('DOMContentLoaded', function () {
    var forms = document.querySelectorAll('[data-profile-picture-form]');

    forms.forEach(function (form) {
        var input = form.querySelector('[data-profile-picture-input]');
        var preview = form.querySelector('[data-profile-picture-preview]');
        var clearInput = form.querySelector('input[name$="-clear"]');

        if (!input || !preview) return;

        var defaultImage = preview.dataset.defaultSrc;
        var originalImage = preview.src;
        var currentObjectUrl = null;

        input.addEventListener('change', function () {
            var selectedFile = input.files[0];

            if (!selectedFile) return;
            if (clearInput) clearInput.checked = false;

            if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
            currentObjectUrl = URL.createObjectURL(selectedFile);
            preview.src = currentObjectUrl;
        });

        if (clearInput) {
            clearInput.addEventListener('change', function () {
                if (clearInput.checked) {
                    input.value = '';
                    preview.src = defaultImage;
                } else {
                    preview.src = originalImage;
                }
            });
        }

        form.addEventListener('submit', function () {
            if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
        });
    });
});
