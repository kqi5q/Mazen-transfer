(() => {
  // لا تغيّر هذه القيمة إلى true قبل اعتماد IPA مناسب والتحقق من Manifest ورابط HTTPS.
  const OTA_READY = false;
  const installButton = document.getElementById("install-button");
  const statusTitle = document.getElementById("status-title");
  const statusDescription = document.getElementById("status-description");

  if (!installButton) return;

  if (OTA_READY) {
    const manifestUrl = new URL("manifest.plist", window.location.href).href;
    const installUrl = `itms-services://?action=download-manifest&url=${manifestUrl}`;
    const link = document.createElement("a");
    link.className = "install-button install-button-ready";
    link.href = installUrl;
    link.setAttribute("aria-label", "تثبيت MAZEN ST عبر iOS OTA");
    link.innerHTML = '<span class="install-symbol" aria-hidden="true">↓</span><span>تثبيت MAZEN ST</span><span class="button-lock">جاهز</span>';
    installButton.replaceWith(link);
    if (statusTitle) statusTitle.textContent = "جاهز للتثبيت";
    if (statusDescription) statusDescription.textContent = "افتح هذه الصفحة في Safari على جهاز iPhone مؤهل ثم ابدأ التثبيت.";
    return;
  }

  installButton.addEventListener("click", (event) => event.preventDefault());
})();
