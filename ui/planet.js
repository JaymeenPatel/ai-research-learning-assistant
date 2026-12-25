// Orthographic ray intersections with a rotating sphere and its equatorial rings.
// The upper strip of bands.webp is the rings' radial density profile.
function gasGiant(host) {
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl', {
    premultipliedAlpha: false,
    antialias: false,
    powerPreference: 'low-power',
  });
  if (!gl) return null;
  const program = gl.createProgram();
  function attach(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  attach(
    gl.VERTEX_SHADER,
    `
    attribute vec2 pos;
    varying vec2 uv;
    void main() {
      uv = pos * vec2(2.254, -1.667);
      gl_Position = vec4(pos,0.,1.);
    }
  `,
  );
  attach(
    gl.FRAGMENT_SHADER,
    `
    precision highp float;
    varying vec2 uv;
    uniform float elapsed;
    uniform vec2 pointer;
    uniform sampler2D bands;
    float sat(float x) { return clamp(x,0.,1.); }
    void main() {
      float tilt = .225 + .026*sin(.23*elapsed) + pointer.y*.004;
      vec2 p = mat2(.9063,.4226,-.4226,.9063)*uv;
      float r = length(p);
      float radius = length(vec2(p.x,p.y/sin(tilt)));
      if (r>1.01 && radius>2.2) discard;
      float z = sqrt(sat(1.-r*r));
      vec3 normal = vec3(uv,z);
      float latitude = p.y*cos(tilt)-z*sin(tilt);
      float longitude = atan(p.x,z*cos(tilt)+p.y*sin(tilt));
      float v = texture2D(bands,vec2(fract(.5+longitude/6.283185+.009*elapsed),
                                     .511+.486*latitude)).r;
      vec3 sun = normalize(vec3(-.86+.005*pointer.x,-.48,-.23));
      float light = dot(normal,sun);
      float s = pow(sat(light+.15),.68);
      vec3 planet = s*(vec3(80.,66.,162.) + v*vec3(118.,119.,117.))
                  + s*s*s*vec3(62.,54.,49.) + (1.+v)*vec3(5.,4.,13.);
      planet += sat(-light)*(1.-v*.6)*pow(sat(uv.x+.5),2.)*vec3(14.,6.,29.);
      float edge = abs(1.-r);
      planet += exp(-edge*12.)*sat(light+.25)*vec3(81.,77.,106.)
              + exp(-edge*95.)*sat(.55+light*.65)*vec3(111.,104.,152.)
              + exp(-edge*25.)*sat(-light)*vec3(21.,13.,45.);
      float alpha = 1.-smoothstep(.995,1.005,r);
      float rings = texture2D(bands,vec2(sat((radius-1.)/1.2),.005)).r;
      if (radius<1. || radius>2.16) rings = 0.;
      if (p.y<0.) rings *= 1.-alpha;
      // A ring particle lies in shadow when its ray toward the sun crosses the sphere.
      vec3 point = vec3(uv,p.y/tan(tilt));
      vec3 nearest = point + max(0.,-dot(point,sun))*sun;
      rings *= .22+.78*smoothstep(.91,1.02,length(nearest));
      float lit = sat(.57-.26*p.x)+.28;
      vec3 ringColor = lit*vec3(204.,164.,255.) + pow(lit,3.)*vec3(64.,54.,55.);
      vec3 col = mix(planet*alpha,ringColor,rings);
      alpha = mix(alpha,1.,rings);
      gl_FragColor = vec4(col/(255.*max(alpha,.001)),alpha);
    }
  `,
  );
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const pos = gl.getAttribLocation(program, 'pos');
  gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0);
  gl.enableVertexAttribArray(pos);
  const elapsed = gl.getUniformLocation(program, 'elapsed');
  const pointer = gl.getUniformLocation(program, 'pointer');
  const image = new Image();
  let ready = false,
    rendered = false;
  image.onload = () => {
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
    gl.generateMipmap(gl.TEXTURE_2D);
    ready = true;
  };
  image.src = 'app/static/bands.webp';
  canvas.addEventListener('webglcontextlost', () => {
    ready = false;
    canvas.remove();
    host.style.backgroundImage = '';
  });
  return (time, x, y) => {
    if (!ready) return;
    const width = Math.ceil(host.clientWidth * Math.min(devicePixelRatio + 0.45, 2));
    if (width !== canvas.width) {
      canvas.width = width;
      canvas.height = Math.round(width / 1.352);
      gl.viewport(0, 0, canvas.width, canvas.height);
    }
    gl.uniform1f(elapsed, time);
    gl.uniform2f(pointer, x, y);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (!rendered) {
      host.appendChild(canvas);
      host.style.backgroundImage = 'none';
      rendered = true;
    }
  };
}
