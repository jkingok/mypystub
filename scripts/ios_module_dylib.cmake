# PRIVATE TEST BUILD: proposed fix for scikit-build-core on iOS.
#
# CMake links MODULE libraries with -bundle on every Apple platform
# (Modules/Platform/Apple-Clang.cmake), and under cibuildwheel's iOS build it
# reports CMAKE_SYSTEM_NAME as Darwin, so nothing changes that for iOS. CPython
# links its own iOS extension modules with -dynamiclib (LDSHARED), and the App
# Store accepts only dylibs in an app's frameworks (ITMS-90124/90171/90210).
#
# Loaded with -DCMAKE_PROJECT_INCLUDE, so it runs after project() has loaded the
# platform files; a plain -D of these variables is overridden by them.
if(SKBUILD_SOABI MATCHES "iphone")
  set(CMAKE_SHARED_MODULE_CREATE_C_FLAGS "-dynamiclib -Wl,-headerpad_max_install_names")
  set(CMAKE_SHARED_MODULE_CREATE_CXX_FLAGS "-dynamiclib -Wl,-headerpad_max_install_names")
endif()
