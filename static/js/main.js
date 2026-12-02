// Global JavaScript for every page. Success messages fade away after a few seconds.
document.addEventListener("DOMContentLoaded", () => {
  setTimeout(() => document.querySelectorAll(".alert-success").forEach(
    a => bootstrap.Alert.getOrCreateInstance(a).close()), 6000);
});